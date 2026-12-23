from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What each job does (Extend, Redraw, Enhance · Face...), kept with it from now on (queue.task), and a column of
    job_info the Queue groups, sorts and searches by (d_task). The jobs already read are told from what sent them."""
    from app import jobdims
    if "task" not in [r[1] for r in c.execute("PRAGMA table_info(queue)")]:
        c.execute("ALTER TABLE queue ADD COLUMN task TEXT")
    if "d_task" not in [r[1] for r in c.execute("PRAGMA table_info(job_info)")]:
        c.execute("ALTER TABLE job_info ADD COLUMN d_task TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS ix_job_info_d_task ON job_info(d_task)")
    rows = c.execute("""SELECT j.id, j.d_text, q.task, q.source, s.kind, s.what FROM job_info j JOIN queue q ON q.id = j.id
                        LEFT JOIN submissions s ON s.prompt_id = j.id""").fetchall()
    said = []
    for jid, text, task, source, kind, what in rows:
        t = jobdims.task_of(task, kind, what, source)
        said.append((t, f"{t.casefold()} {text or ''}".strip() if t else text, jid))
    c.executemany("UPDATE job_info SET d_task = ?, d_text = ?, summary = json_set(summary, '$.task', ?) WHERE id = ?",
                  [(t, text, t or None, jid) for t, text, jid in said])
    # the search reads job_text: written again for these jobs from their new text (db.JOB_TEXT keeps it from now on)
    c.execute("DELETE FROM job_text")
    c.execute("INSERT INTO job_text (rowid, text) SELECT w.n, j.d_text FROM job_words w JOIN job_info j ON j.id = w.id WHERE j.d_text IS NOT NULL")
