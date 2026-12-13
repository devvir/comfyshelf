from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What each measure of likeness keeps of an image (app/looks), by the file's content."""
    c.execute("""CREATE TABLE IF NOT EXISTS looks (
                   sha256  TEXT NOT NULL,
                   measure TEXT NOT NULL,
                   v       BLOB NOT NULL,
                   at      REAL,
                   PRIMARY KEY (sha256, measure)
                 )""")
