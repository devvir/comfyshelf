from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A job's submission found by the job's id (the queue reads what each job gives its images). An index only."""
    c.execute("CREATE INDEX IF NOT EXISTS ix_sub_prompt ON submissions(prompt_id)")
