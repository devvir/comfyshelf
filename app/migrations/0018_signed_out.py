from __future__ import annotations

import sqlite3

from ..db import SIGNED_OUT, run


def up(c: sqlite3.Connection) -> None:
    """Sessions ended by signing out (users.py)."""
    run(c, SIGNED_OUT)
