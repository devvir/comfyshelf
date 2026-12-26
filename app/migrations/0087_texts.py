from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What a space changed of the texts ComfyShelf tells a model (app/texts), and what a language model was told for each
    thing it wrote."""
    c.execute("""CREATE TABLE IF NOT EXISTS texts (
        profile INTEGER NOT NULL, of TEXT NOT NULL, entry TEXT NOT NULL,   -- of: the set's id
        own INTEGER NOT NULL DEFAULT 0, label TEXT, grp TEXT,              -- own: added by the user
        vals TEXT NOT NULL DEFAULT '{}', off INTEGER NOT NULL DEFAULT 0,   -- vals: only what differs from ComfyShelf's
        at REAL NOT NULL, PRIMARY KEY (profile, of, entry))""")
    if "told" not in {r[1] for r in c.execute("PRAGMA table_info(prompt_rewrites)")}:
        c.execute("ALTER TABLE prompt_rewrites ADD COLUMN told TEXT")
