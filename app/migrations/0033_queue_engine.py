from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Which engine a job was handed to (app/engines.py): one engine for each card."""
    if "engine" not in {r[1] for r in c.execute("PRAGMA table_info(queue)")}:
        c.execute("ALTER TABLE queue ADD COLUMN engine TEXT")
