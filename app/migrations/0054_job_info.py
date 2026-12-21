from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What each job is, kept in a table of its own (queue.describe). Written into the queue's rows (0053), every
    summary rewrote its job's whole row, workflow included: gigabytes for a long queue. The jobs are read again into
    job_info by the background; the queue's columns are left unused (dropping them would rewrite every row again)."""
    c.execute("""CREATE TABLE IF NOT EXISTS job_info (id TEXT PRIMARY KEY, summary TEXT NOT NULL, job_sig TEXT, k_model TEXT,
                 k_w INTEGER, k_h INTEGER, k_steps INTEGER, as_image TEXT)""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_job_info_key ON job_info(id, k_model, k_w, k_h, k_steps, job_sig)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_job_info_sig ON job_info(job_sig, id)")
    for ix in ("ix_queue_unread", "ix_queue_key", "ix_queue_line", "ix_queue_sig"):
        c.execute(f"DROP INDEX IF EXISTS {ix}")
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_line ON queue(state, position, id)")
