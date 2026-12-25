from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Where each of the engine's inputs can be put back from (engine_files.source): the input folder is cleaned
    after the jobs that used them (input_folder.py)."""
    if "source" not in [r[1] for r in c.execute("PRAGMA table_info(engine_files)")]:
        c.execute("ALTER TABLE engine_files ADD COLUMN source TEXT")
