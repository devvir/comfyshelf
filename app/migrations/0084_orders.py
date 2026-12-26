from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What was asked for many files at once, kept until its jobs are all in the queue (app/orders/)."""
    c.execute("""CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, profile INTEGER NOT NULL DEFAULT 0, user INTEGER, sources TEXT NOT NULL, request TEXT NOT NULL,
        total INTEGER NOT NULL, done INTEGER NOT NULL DEFAULT 0, place REAL, step REAL, outcome TEXT, created_at REAL)""")
