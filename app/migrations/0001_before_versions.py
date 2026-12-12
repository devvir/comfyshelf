from __future__ import annotations

import sqlite3

from ..db import SCHEMA, _no_id_reuse, run


def up(c: sqlite3.Connection) -> None:
    """Everything before numbered migrations, as the checks that did it then: columns, a looser aliases
    table, ids never reused, the indexes of now."""
    cols = {r["name"] for r in c.execute("PRAGMA table_info(images)")}
    for col in ("gen_sig", "family"):
        if col not in cols:
            c.execute(f"ALTER TABLE images ADD COLUMN {col} TEXT")
    sub = {r["name"] for r in c.execute("PRAGMA table_info(submissions)")}
    for col in ("kind", "batch"):
        if sub and col not in sub:
            c.execute(f"ALTER TABLE submissions ADD COLUMN {col} TEXT")
    sql = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='aliases'").fetchone()
    if sql and "CHECK" in sql[0]:  # it only allowed models and LoRAs
        c.execute("ALTER TABLE aliases RENAME TO aliases_old")
        c.execute("CREATE TABLE aliases (kind TEXT NOT NULL, name TEXT NOT NULL, alias TEXT NOT NULL, PRIMARY KEY (kind, name))")
        c.execute("INSERT INTO aliases SELECT kind, name, alias FROM aliases_old")
        c.execute("DROP TABLE aliases_old")
    _no_id_reuse(c)
    for ix in ("ix_images_prompt", "ix_images_model"):
        c.execute(f"DROP INDEX IF EXISTS {ix}")
    run(c, SCHEMA, lenient=True)  # the tables and indexes added since
