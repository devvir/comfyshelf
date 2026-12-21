from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """The model archive keeps each file's hash and whether it is whole (app/model_check.py)."""
    have = {r[1] for r in c.execute("PRAGMA table_info(model_archive)")}
    for col, kind in (("sha256", "TEXT"), ("complete", "INTEGER")):
        if col not in have:
            c.execute(f"ALTER TABLE model_archive ADD COLUMN {col} {kind}")
