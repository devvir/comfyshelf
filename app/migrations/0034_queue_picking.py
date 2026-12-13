from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What picking a job for an engine keeps on the job (app/dispatch.py): the engine root said it runs on, how
    often a job behind it was taken first, and why it was taken ahead of others."""
    have = {r[1] for r in c.execute("PRAGMA table_info(queue)")}
    for col, kind in (("pin", "TEXT"), ("skips", "INTEGER NOT NULL DEFAULT 0"), ("why", "TEXT")):
        if col not in have:
            c.execute(f"ALTER TABLE queue ADD COLUMN {col} {kind}")
