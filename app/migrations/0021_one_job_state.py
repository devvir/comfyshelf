from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What was sent and is no longer waiting or running takes its end from the queue (or, when the queue has
    forgotten it, is marked as removed): from here on both are written together when a job ends (jobqueue)."""
    have = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if not {"submissions", "queue"} <= have:
        return
    c.execute("""UPDATE submissions SET status = 'done' WHERE status = 'queued'
                 AND prompt_id IN (SELECT id FROM queue WHERE state = 'done')""")
    c.execute("""UPDATE submissions SET status = 'error', error = coalesce((SELECT error FROM queue WHERE id = submissions.prompt_id), 'removed from the queue')
                 WHERE status = 'queued' AND coalesce(prompt_id, '') NOT IN (SELECT id FROM queue WHERE state IN ('waiting', 'running'))""")
