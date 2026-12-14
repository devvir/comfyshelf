from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Which jobs wait, read from an index alone, with when each was queued (waiting.py's mark): row numbers are
    used again once the queue is emptied, so they alone cannot tell two sets of waiting jobs apart."""
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_waiting ON queue(state, position, created_at)")
