from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What root lets each user do (app/limits.py), one row per switch root has set. The permission to download, a
    column of users until now, is the first of them."""
    c.execute("CREATE TABLE IF NOT EXISTS user_limits (user INTEGER NOT NULL, what TEXT NOT NULL, may INTEGER NOT NULL, PRIMARY KEY (user, what))")
    if "can_download" in {r[1] for r in c.execute("PRAGMA table_info(users)")}:
        c.execute("INSERT OR IGNORE INTO user_limits (user, what, may) SELECT id, 'download', 1 FROM users WHERE can_download = 1 AND role = 'user'")
