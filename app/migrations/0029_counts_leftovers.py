from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What earlier ways of counting left behind: the ch_ triggers and their table, and counts kept before they were
    per space (made again, per space, by counts.setup)."""
    for (name,) in c.execute(r"SELECT name FROM sqlite_master WHERE type = 'trigger' AND name LIKE 'ch\_%' ESCAPE '\'").fetchall():
        c.execute(f"DROP TRIGGER {name}")
    c.execute("DROP TABLE IF EXISTS changed")
    if c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'counts'").fetchone() and "profile" not in {r[1] for r in c.execute("PRAGMA table_info(counts)")}:
        c.execute("DROP TABLE counts")
