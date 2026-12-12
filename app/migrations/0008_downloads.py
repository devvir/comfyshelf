from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Who may download models: a switch per user, root's to set."""
    if "can_download" not in {r[1] for r in c.execute("PRAGMA table_info(users)")}:
        c.execute("ALTER TABLE users ADD COLUMN can_download INTEGER NOT NULL DEFAULT 0")
