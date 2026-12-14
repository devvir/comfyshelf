from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """The size an image was generated at, where a later pass enlarged it (made.py): an enhanced image is described
    as its original is, its size included. NULL: the file's own size."""
    have = {r[1] for r in c.execute("PRAGMA table_info(images)")}
    for col in ("gen_w", "gen_h"):
        if col not in have:
            c.execute(f"ALTER TABLE images ADD COLUMN {col} INTEGER")
