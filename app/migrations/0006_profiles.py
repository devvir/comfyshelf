from __future__ import annotations

import sqlite3

from ..db import SCHEMA, run


def up(c: sqlite3.Connection) -> None:
    """Users and profiles (users.py): every image and job in a space; what was there is root's own."""
    for table in ("images", "queue"):
        if "profile" not in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
            c.execute(f"ALTER TABLE {table} ADD COLUMN profile INTEGER NOT NULL DEFAULT 0")
    if "user" not in {r[1] for r in c.execute("PRAGMA table_info(queue)")}:
        c.execute("ALTER TABLE queue ADD COLUMN user INTEGER")
    run(c, SCHEMA[SCHEMA.index("CREATE INDEX IF NOT EXISTS ix_images_profile"):SCHEMA.index("-- the gallery's pages")])
    run(c, SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS users ("):SCHEMA.index("CREATE TABLE IF NOT EXISTS model_files (")])
