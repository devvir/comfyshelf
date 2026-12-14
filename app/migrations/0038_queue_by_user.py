from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Two lookups that read a whole table: a user's jobs (the limits of a user's space, counted each time a task is
    queued), and everything one image or job has of its own (jobvalues.py)."""
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_user ON queue(user, state, position)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_attribute_values_target ON attribute_values(target)")
