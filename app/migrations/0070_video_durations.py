from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A video's length, kept with it. Videos already in the library are read in the background
    (app/background/durations.py), not here: an upgrade does not wait on reading every video."""
    if "duration" not in [r[1] for r in c.execute("PRAGMA table_info(images)")]:
        c.execute("ALTER TABLE images ADD COLUMN duration REAL")
