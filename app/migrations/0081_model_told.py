from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What each model file says it is (told.py), read from its header."""
    c.execute("""CREATE TABLE IF NOT EXISTS model_told (
                   path TEXT PRIMARY KEY, size INTEGER NOT NULL, mtime REAL NOT NULL, rules INTEGER NOT NULL, family TEXT, starts TEXT)""")
