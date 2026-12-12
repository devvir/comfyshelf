from __future__ import annotations

import sqlite3

from ..db import SCHEMA, statements


def up(c: sqlite3.Connection) -> None:
    """Short names and notes belong to each user. What there was stays as what everyone starts with (user 0)."""
    for table, col in (("aliases", "alias"), ("notes", "note")):
        if "user" in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
            continue
        c.execute(f"ALTER TABLE {table} RENAME TO {table}_old")
        c.execute(next(x for x in statements(SCHEMA) if f"CREATE TABLE IF NOT EXISTS {table} " in x))
        c.execute(f"INSERT INTO {table} (kind, name, {col}, user) SELECT kind, name, {col}, 0 FROM {table}_old")
        c.execute(f"DROP TABLE {table}_old")
