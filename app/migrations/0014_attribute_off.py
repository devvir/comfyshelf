from __future__ import annotations

from ..attributes import defined
import sqlite3

from ..db import run


def up(c: sqlite3.Connection) -> None:
    """Single attributes root switches off for everyone."""
    run(c, defined.TABLE)
