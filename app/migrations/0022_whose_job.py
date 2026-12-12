from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Each job sent remembers its space (taken from the queue for those still there), so an image is never matched
    with a job of another space that happened to send the same graph."""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'submissions'").fetchone():
        return
    if "profile" not in {r[1] for r in c.execute("PRAGMA table_info(submissions)")}:
        c.execute("ALTER TABLE submissions ADD COLUMN profile INTEGER NOT NULL DEFAULT 0")
    cols = lambda t: {r[1] for r in c.execute(f"PRAGMA table_info({t})")}
    if "profile" in cols("queue"):
        c.execute("UPDATE submissions SET profile = (SELECT profile FROM queue WHERE id = submissions.prompt_id) WHERE prompt_id IN (SELECT id FROM queue)")
    if "profile" in cols("images") and "profile" in cols("queue"):
        c.execute("""UPDATE submissions SET profile = (SELECT profile FROM images WHERE id = submissions.source_id)
                     WHERE source_id IN (SELECT id FROM images) AND coalesce(prompt_id, '') NOT IN (SELECT id FROM queue)""")
