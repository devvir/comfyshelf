from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A failed job keeps the values it was given beside it (failed.py)."""
    if "given" not in [r[1] for r in c.execute("PRAGMA table_info(queue)")]:
        c.execute("ALTER TABLE queue ADD COLUMN given TEXT")
