from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What each job is, read from its graph once and kept with it (queue.describe): a long queue is no longer read
    whole on every look, nor again after each restart. Its counts and times are summed by the database, and its card
    while it waits (waiting.py) is read from what was kept."""
    have = {r[1] for r in c.execute("PRAGMA table_info(queue)")}
    for col, kind in (("summary", "TEXT"), ("job_sig", "TEXT"), ("k_model", "TEXT"), ("k_w", "INTEGER"), ("k_h", "INTEGER"), ("k_steps", "INTEGER"), ("as_image", "TEXT")):
        if col not in have:
            c.execute(f"ALTER TABLE queue ADD COLUMN {col} {kind}")
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_unread ON queue(state, position) WHERE summary IS NULL")
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_key ON queue(state, profile, k_model, k_w, k_h, k_steps)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_line ON queue(state, position, created_at, profile, k_model, k_w, k_h, k_steps)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_sig ON queue(job_sig, state, position)")
