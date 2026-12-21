from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Whether an enhancement keeps its original in the gallery is chosen in its own window, job by job
    (submissions.keep_source), no longer by two settings of Tools > Enhance (their values are dropped). What was
    done to it is kept too (submissions.what), for its artifact's label."""
    have = {r[1] for r in c.execute("PRAGMA table_info(submissions)")}
    if "keep_source" not in have:
        c.execute("ALTER TABLE submissions ADD COLUMN keep_source INTEGER NOT NULL DEFAULT 0")
    if "what" not in have:  # what was done to the source: its artifact's label says it (Before face)
        c.execute("ALTER TABLE submissions ADD COLUMN what TEXT")
    c.execute("DELETE FROM settings WHERE key IN ('pref:enhance.result.original_in_gallery', 'pref:enhance.result.extended_in_gallery')")
