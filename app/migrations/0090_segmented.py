from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A long video worked on in pieces (app/segments.py): what was asked, and each piece's job."""
    c.execute("""CREATE TABLE IF NOT EXISTS segmented (id INTEGER PRIMARY KEY AUTOINCREMENT, profile INTEGER NOT NULL, source INTEGER, beside TEXT NOT NULL,
                 what TEXT, keep INTEGER NOT NULL DEFAULT 0, total INTEGER NOT NULL, state TEXT NOT NULL, created_at REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS segmented_parts (job TEXT PRIMARY KEY, of INTEGER NOT NULL, n INTEGER NOT NULL, head INTEGER NOT NULL,
                 kept INTEGER NOT NULL, rate REAL NOT NULL, image INTEGER)""")
    c.execute("CREATE INDEX IF NOT EXISTS segmented_parts_of ON segmented_parts(of)")
