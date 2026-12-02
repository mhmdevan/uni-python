import os
import socket
from typing import BinaryIO
from urllib.parse import urlsplit

import httpx

from .content import get_cid


def peer_urls() -> list[str]:
    peer = os.getenv("IPFS_PEER", "").rstrip("/")
    peers = [peer] if peer else []
    discovery_host = os.getenv("IPFS_DISCOVERY_HOST")
    if not discovery_host:
        return peers

    try:
        own_ip = socket.gethostbyname(socket.gethostname())
        addresses = set(socket.gethostbyname_ex(discovery_host)[2])
    except OSError:
        return peers

    addresses.discard(own_ip)
    if peer:
        try:
            addresses.discard(socket.gethostbyname(urlsplit(peer).hostname))
        except OSError:
            pass

    peers.extend(f"http://{address}:8000" for address in sorted(addresses))
    return peers


def fetch_object(
    client: httpx.Client, peers: list[str], kind: str, cid: str
) -> bytes | None:
    for peer in peers:
        try:
            response = client.get(f"{peer}/{kind}/{cid}", params={"local": "true"})
        except httpx.RequestError:
            continue
        if response.status_code == 200 and get_cid(response.content) == cid:
            return response.content
    return None


def replicate_file(
    client: httpx.Client, peers: list[str], cid: str, file: BinaryIO
) -> bool:
    copied = False
    for peer in peers:
        file.seek(0)
        try:
            response = client.put(
                f"{peer}/replicas/{cid}",
                files={"file": ("replica.bin", file, "application/octet-stream")},
                timeout=httpx.Timeout(30.0, connect=3.0),
            )
        except httpx.RequestError:
            continue
        if response.status_code == 204:
            copied = True
    return copied
