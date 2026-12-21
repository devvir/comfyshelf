from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """job_info's index with a job's kind in it (job_sig), on every database: 0054 was changed after some had run it,
    and those kept the index without it. The line's index too, for those."""
    c.execute("DROP INDEX IF EXISTS ix_job_info_key")
    c.execute("CREATE INDEX ix_job_info_key ON job_info(id, k_model, k_w, k_h, k_steps, job_sig)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_line ON queue(state, position, id)")
