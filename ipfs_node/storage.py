import os

import psycopg
from psycopg import Connection


def connect() -> Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)


def init_db() -> None:
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS objects (
                kind text NOT NULL,
                cid text NOT NULL,
                data bytea NOT NULL,
                PRIMARY KEY (kind, cid)
            )
        """)


def get_object(db: Connection, kind: str, cid: str) -> bytes | None:
    row = db.execute(
        "SELECT data FROM objects WHERE kind = %s AND cid = %s", (kind, cid)
    ).fetchone()
    return row[0] if row is not None else None


def save_object(db: Connection, kind: str, cid: str, data: bytes) -> None:
    db.execute(
        "INSERT INTO objects (kind, cid, data) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
        (kind, cid, data),
    )


def save_file(cid: str, manifest: bytes, blocks: dict[str, bytes]) -> None:
    with connect() as db, db.transaction():
        # A fixed order avoids deadlocks when uploads share blocks.
        for block_cid in sorted(blocks):
            save_object(db, "blocks", block_cid, blocks[block_cid])
        save_object(db, "manifests", cid, manifest)
