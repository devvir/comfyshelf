from __future__ import annotations

import json
import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What the Queue's list is sorted, grouped and searched by becomes columns of job_info (app/jobdims.py), filled
    for the jobs already read from their summaries, with an index each: the database orders and pages the list.
    What each job's time depends on gets a number (job_keys) kept on its queue row, in an index of the line: a job's
    place in line and the work ahead of it are counted from that index."""
    from app import jobdims
    have = [r[1] for r in c.execute("PRAGMA table_info(job_info)")]
    for col in jobdims.COLS:
        if col not in have:
            c.execute(f"ALTER TABLE job_info ADD COLUMN {col} TEXT")
    last = ""
    while True:
        rows = c.execute("""SELECT j.id, j.summary, q.source FROM job_info j LEFT JOIN queue q ON q.id = j.id
                            WHERE j.id > ? AND j.d_text IS NULL ORDER BY j.id LIMIT 2000""", (last,)).fetchall()
        if not rows:
            break
        out = []
        for pid, summary, source in rows:
            try:
                info = json.loads(summary)
            except ValueError:
                info = {}
            out.append((*jobdims.dims(info if isinstance(info, dict) else {}, source), pid))
        c.executemany(f"UPDATE job_info SET {', '.join(f'{x} = ?' for x in jobdims.COLS)} WHERE id = ?", out)
        last = rows[-1][0]
    for col in jobdims.COLS:
        if col not in jobdims.PLAIN:
            c.execute(f"CREATE INDEX IF NOT EXISTS ix_job_info_{col} ON job_info({col})")
    c.execute("CREATE TABLE IF NOT EXISTS job_keys (kid INTEGER PRIMARY KEY, k TEXT NOT NULL UNIQUE)")
    c.execute("INSERT OR IGNORE INTO job_keys (k) SELECT DISTINCT d_key FROM job_info WHERE d_key IS NOT NULL")
    if "kid" not in [r[1] for r in c.execute("PRAGMA table_info(queue)")]:
        c.execute("ALTER TABLE queue ADD COLUMN kid INTEGER")
    # the jobs still in line alone: a finished job's is never asked for
    c.execute("""UPDATE queue SET kid = (SELECT k.kid FROM job_info j JOIN job_keys k ON k.k = j.d_key WHERE j.id = queue.id)
                 WHERE state IN ('waiting', 'running')""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_ahead ON queue(state, position, created_at, profile, kid)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_queue_place ON queue(id, state, profile, position, created_at)")
