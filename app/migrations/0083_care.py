from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What a job tried again was given to better its chances (care.py)."""
    if "care" not in {r[1] for r in c.execute("PRAGMA table_info(queue)")}:
        c.execute("ALTER TABLE queue ADD COLUMN care TEXT")
