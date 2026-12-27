from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """The jobs queued to make a picture for an extension (app/owned.py): what they make is the extension's own."""
    c.execute("CREATE TABLE IF NOT EXISTS owned_jobs (job TEXT PRIMARY KEY, owner TEXT NOT NULL, profile INTEGER NOT NULL, at REAL NOT NULL)")
