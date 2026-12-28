from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Where in a job the machine's memory is taken (app/steps.py): the steps of the last job with these models at this size."""
    c.execute("CREATE TABLE IF NOT EXISTS steps_seen (models TEXT PRIMARY KEY, steps TEXT NOT NULL, at REAL)")
