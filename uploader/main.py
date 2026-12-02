import os

import httpx
from fastapi import FastAPI, HTTPException

app = FastAPI(title="uploader")


def make_image() -> bytes:
    width, height = 400, 300
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            pixels.extend((x % 256, y % 256, (x + y) % 256))

    header = f"P6\n{width} {height}\n255\n".encode("ascii")
    return header + pixels


@app.post("/upload", summary="Создать и загрузить изображение")
def upload_image() -> dict[str, str]:
    node = os.getenv("IPFS_NODE", "http://ipfs-node-1:8000").rstrip("/")
    try:
        response = httpx.put(
            f"{node}/files",
            files={"file": ("gradient.ppm", make_image(), "image/x-portable-pixmap")},
            timeout=httpx.Timeout(60.0, connect=3.0),
            trust_env=False,
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise HTTPException(502, "Не удалось загрузить изображение на ipfs-node") from error
    return response.json()
