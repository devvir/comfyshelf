from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Convert to video lists families, not templates: the lists of templates users had are not read any more."""
    c.execute("DELETE FROM settings WHERE key LIKE 'pref%convert.menu.entries'")
