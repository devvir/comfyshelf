from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A picture that is an extension's own (app/owned.py): which extension's."""
    if "owner" not in {r[1] for r in c.execute("PRAGMA table_info(images)")}:
        c.execute("ALTER TABLE images ADD COLUMN owner TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS images_owner ON images(profile, owner, id) WHERE owner IS NOT NULL")
