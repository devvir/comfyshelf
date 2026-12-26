from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Films are the extension Movies' now (extensions/movies). It takes those there are when it first runs, and drops
    these tables; with none written they go here."""
    if not c.execute("SELECT 1 FROM films LIMIT 1").fetchone():
        c.execute("DROP TABLE film_scenes")
        c.execute("DROP TABLE films")
