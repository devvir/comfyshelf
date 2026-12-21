from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Stored files called incomplete by an older check (a header it could not read) are checked again."""
    c.execute("UPDATE model_archive SET complete = NULL WHERE complete = 0")
