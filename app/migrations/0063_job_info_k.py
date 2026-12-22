from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """The index the whole queue's sums are read from (queue._whole), and job_info without the rows of jobs the queue
    no longer holds: those sums count every row."""
    c.execute("CREATE INDEX IF NOT EXISTS ix_job_info_k ON job_info(k_model, k_w, k_h, k_steps)")
    c.execute("DELETE FROM job_info WHERE id NOT IN (SELECT id FROM queue)")
