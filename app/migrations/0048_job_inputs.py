from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A job's pictures handed to the engine when the job is (jobqueue.py), not when it is queued: queueing is a put,
    and each picture goes to the engine that runs its job."""
    if "inputs" not in {r[1] for r in c.execute("PRAGMA table_info(queue)")}:
        c.execute("ALTER TABLE queue ADD COLUMN inputs TEXT")
