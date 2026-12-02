from contextlib import asynccontextmanager
from typing import Annotated, BinaryIO

import httpx
from fastapi import FastAPI, File, HTTPException, Path, Response, UploadFile
from psycopg import Connection
from pydantic import BaseModel

from . import storage
from .content import assemble_file, get_cid, make_manifest, split_chunks
from .peers import fetch_object, peer_urls, replicate_file

CID = Annotated[str, Path(pattern=r"^[0-9a-f]{64}$")]
FilePart = Annotated[UploadFile, File()]
BINARY_RESPONSE = {
    200: {"content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}
}


class FileCID(BaseModel):
    cid: str


class Manifest(BaseModel):
    chunks: list[str]


@asynccontextmanager
async def lifespan(app: FastAPI):
    storage.init_db()
    with httpx.Client(timeout=3.0, trust_env=False) as client:
        app.state.client = client
        yield


app = FastAPI(title="ipfs-node", lifespan=lifespan)


def store_file(file: BinaryIO, expected_cid: str | None = None) -> str:
    chunk_cids = []
    blocks = {}
    for chunk in split_chunks(file):
        chunk_cid = get_cid(chunk)
        chunk_cids.append(chunk_cid)
        blocks[chunk_cid] = chunk

    manifest = make_manifest(chunk_cids)
    cid = get_cid(manifest)
    if expected_cid is not None and cid != expected_cid:
        raise HTTPException(422, "CID файла не совпадает с указанным")

    storage.save_file(cid, manifest, blocks)
    return cid


def read_object(db: Connection, kind: str, cid: str, peers: list[str]) -> bytes:
    data = storage.get_object(db, kind, cid)
    if data is not None:
        return data

    data = fetch_object(app.state.client, peers, kind, cid)
    if data is None:
        raise HTTPException(404, f"Объект {kind}/{cid} не найден")
    storage.save_object(db, kind, cid, data)
    return data


def download_object(kind: str, cid: str, local: bool) -> bytes:
    with storage.connect() as db:
        return read_object(db, kind, cid, [] if local else peer_urls())


@app.put("/files", summary="Загрузить файл")
def upload_file(file: FilePart) -> FileCID:
    cid = store_file(file.file)
    peers = peer_urls()
    if peers and not replicate_file(app.state.client, peers, cid, file.file):
        raise HTTPException(503, "Файл сохранён локально, реплики недоступны")
    return FileCID(cid=cid)


@app.get("/files/{cid}", summary="Скачать файл", response_class=Response, responses=BINARY_RESPONSE)
def download_file(cid: CID) -> Response:
    peers = peer_urls()
    with storage.connect() as db:
        manifest = read_object(db, "manifests", cid, peers)

        def read_block(block_cid: str) -> bytes:
            return read_object(db, "blocks", block_cid, peers)

        data = assemble_file(manifest, read_block)
    return Response(data, media_type="application/octet-stream")


@app.get("/manifests/{cid}", summary="Получить манифест", response_model=Manifest)
def get_manifest(cid: CID, local: bool = False) -> Response:
    data = download_object("manifests", cid, local)
    return Response(data, media_type="application/json")


@app.get("/blocks/{cid}", summary="Получить блок", response_class=Response, responses=BINARY_RESPONSE)
def get_block(cid: CID, local: bool = False) -> Response:
    data = download_object("blocks", cid, local)
    return Response(data, media_type="application/octet-stream")


@app.put("/replicas/{cid}", status_code=204, include_in_schema=False)
def receive_replica(cid: CID, file: FilePart) -> Response:
    store_file(file.file, expected_cid=cid)
    return Response(status_code=204)
