from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A job's lane: side for a quick job the side engines take (Counts alone, side.py), so the cards never wait
    behind it; none for the cards' jobs."""
    if "lane" not in {r[1] for r in c.execute("PRAGMA table_info(queue)")}:
        c.execute("ALTER TABLE queue ADD COLUMN lane TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_lane ON queue(state, lane, position)")
