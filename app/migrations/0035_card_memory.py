from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Choosing a card by memory (app/dispatch.py): the most memory a set of models really took on a card, learned
    from jobs that ran; and whether a job that ran out of memory was already tried on another card."""
    c.execute("""CREATE TABLE IF NOT EXISTS needs (
                   models TEXT PRIMARY KEY,
                   peak   INTEGER NOT NULL,
                   at     REAL
                 )""")
    if "retried" not in {r[1] for r in c.execute("PRAGMA table_info(queue)")}:
        c.execute("ALTER TABLE queue ADD COLUMN retried INTEGER NOT NULL DEFAULT 0")
