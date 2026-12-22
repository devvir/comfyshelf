from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What the run still going made so far, counted beside the queue (its finished jobs are no longer kept for it)."""
    c.execute("CREATE TABLE IF NOT EXISTS run_counts (profile INTEGER PRIMARY KEY, done INTEGER NOT NULL DEFAULT 0, failed INTEGER NOT NULL DEFAULT 0)")
    since = c.execute("SELECT value FROM settings WHERE key = 'notify.idle_at'").fetchone()
    c.execute("""INSERT OR REPLACE INTO run_counts (profile, done, failed)
                 SELECT profile, SUM(state = 'done'), SUM(state = 'failed') FROM queue
                 WHERE state IN ('done', 'failed') AND finished_at > ? GROUP BY profile""", (float(since[0]) if since and since[0] else 0.0,))
