from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """The model archive (app/archive.py): what it holds, and the moves asked for."""
    from app.archive import TABLES
    c.executescript(TABLES)
