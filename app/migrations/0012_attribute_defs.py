from __future__ import annotations

from ..attributes import defined
import sqlite3

from ..db import run


def up(c: sqlite3.Connection) -> None:
    """Attributes root defines in Settings, modules switched off, and where each user shows each attribute."""
    run(c, defined.TABLE)
