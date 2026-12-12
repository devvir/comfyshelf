from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Deleted images stay as rows, in the trash (missing = 2), until restored or deleted for good."""
    have = {r[1] for r in c.execute("PRAGMA table_info(images)")}
    for col, typ in (("trashed", "REAL"), ("origin", "TEXT")):
        if col not in have:
            c.execute(f"ALTER TABLE images ADD COLUMN {col} {typ}")
