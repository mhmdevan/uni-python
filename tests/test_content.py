from io import BytesIO

import pytest

from ipfs_node.content import assemble_file, get_cid, make_manifest, split_chunks


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"abcdefghij", [b"abcd", b"efgh", b"ij"]),
        (b"abcdefgh", [b"abcd", b"efgh"]),
        (b"", []),
    ],
)
def test_split_chunks(data: bytes, expected: list[bytes]) -> None:
    assert list(split_chunks(BytesIO(data), chunk_size=4)) == expected


def test_get_cid() -> None:
    assert get_cid(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_assemble_file() -> None:
    first = get_cid(b"first")
    second = get_cid(b"second")
    blocks = {first: b"first", second: b"second"}
    manifest = make_manifest([second, first, second])

    assert assemble_file(manifest, blocks.__getitem__) == b"secondfirstsecond"


def test_assemble_empty_file() -> None:
    assert assemble_file(make_manifest([]), {}.__getitem__) == b""
