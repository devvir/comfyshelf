from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Each checker's result keeps the settings it was made with (its model and options), so a later run skips an
    image a checker already looked at with the same settings, and asks about one looked at with others. Results
    from before have none: a run asks about them as about changed settings."""
    if "settings" not in {r[1] for r in c.execute("PRAGMA table_info(inspections)")}:
        c.execute("ALTER TABLE inspections ADD COLUMN settings TEXT")
