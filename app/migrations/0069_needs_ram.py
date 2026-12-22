from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What a set of models was seen to take of the machine's memory, beside what it took on the card."""
    if "ram" not in [r[1] for r in c.execute("PRAGMA table_info(needs)")]:
        c.execute("ALTER TABLE needs ADD COLUMN ram INTEGER")
