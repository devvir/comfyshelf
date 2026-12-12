from __future__ import annotations

import sqlite3

from ..db import run


def up(c: sqlite3.Connection) -> None:
    """Whose the engine's input and temporary files are (engine_files.py)."""
    from .. import engine_files
    run(c, engine_files.TABLE)
