from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """The words of each job in line get a text index (job_text, by runs of three letters), filled from the jobs
    already read: a search in the Queue is answered from it. Each job has a number there (job_words). Triggers keep
    both from now on (db.JOB_TEXT)."""
    c.execute("CREATE TABLE IF NOT EXISTS job_words (n INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE)")
    c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS job_text USING fts5(text, tokenize='trigram')")
    c.execute("DELETE FROM job_text")
    c.execute("DELETE FROM job_words")
    c.execute("INSERT INTO job_words (id) SELECT id FROM job_info WHERE d_text IS NOT NULL")
    c.execute("INSERT INTO job_text (rowid, text) SELECT w.n, j.d_text FROM job_words w JOIN job_info j ON j.id = w.id")
