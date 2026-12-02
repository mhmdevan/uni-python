import hashlib
import json
from collections.abc import Callable, Iterator
from typing import BinaryIO

CHUNK_SIZE = 64 * 1024


def split_chunks(file: BinaryIO, chunk_size: int = CHUNK_SIZE) -> Iterator[bytes]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    while chunk := file.read(chunk_size):
        yield chunk


def get_cid(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_manifest(chunk_cids: list[str]) -> bytes:
    return json.dumps({"chunks": chunk_cids}, separators=(",", ":")).encode("utf-8")


def assemble_file(manifest: bytes, read_block: Callable[[str], bytes]) -> bytes:
    chunk_cids = json.loads(manifest)["chunks"]
    return b"".join(read_block(cid) for cid in chunk_cids)
