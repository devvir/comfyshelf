from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Inspect's tables: what checkers found, and the jobs still running."""
    from ..inspection import store
    c.executescript(store.TABLE)
