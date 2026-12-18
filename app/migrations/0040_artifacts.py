from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Artifacts (artifacts.py): the pictures a job kept along the way, and an enhanced image's original. An image
    says which job made it (images.job), which is how it finds them."""
    cols = {r[1] for r in c.execute("PRAGMA table_info(images)")}
    if "job" not in cols:
        c.execute("ALTER TABLE images ADD COLUMN job TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS ix_images_job ON images(job)")
    c.execute("""CREATE TABLE IF NOT EXISTS artifacts (
      id        INTEGER PRIMARY KEY AUTOINCREMENT,
      job       TEXT NOT NULL,
      kind      TEXT NOT NULL,
      label     TEXT NOT NULL,
      ord       INTEGER NOT NULL DEFAULT 0,
      path      TEXT NOT NULL,
      sha256    TEXT,
      width     INTEGER, height INTEGER,
      made_at   REAL,
      profile   INTEGER NOT NULL DEFAULT 0,
      graph_json TEXT
    )""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_artifacts_job ON artifacts(job, ord)")
