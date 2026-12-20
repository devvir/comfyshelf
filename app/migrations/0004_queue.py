from __future__ import annotations

import sqlite3

from ..db import SCHEMA, run


def up(c: sqlite3.Connection) -> None:
    """ComfyShelf's own queue (jobqueue.py)."""
    run(c, SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS queue ("):SCHEMA.index("CREATE INDEX IF NOT EXISTS ix_sub_sig")], lenient=True)  # its lanes come later (0049)
