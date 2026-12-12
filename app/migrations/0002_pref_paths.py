from __future__ import annotations

import sqlite3

from ..db import _PREF_PATHS


def up(c: sqlite3.Connection) -> None:
    """Settings named by their page, section and name."""
    for old, new in _PREF_PATHS.items():
        c.execute("UPDATE settings SET key = ? WHERE key = ?", ("pref:" + new, "pref:" + old))
