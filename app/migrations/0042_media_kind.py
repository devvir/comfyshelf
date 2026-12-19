from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Each file's kind, images or videos: the gallery shows one kind at a time. The files already known are all
    images except those whose name says video."""
    if "kind" not in {r[1] for r in c.execute("PRAGMA table_info(images)")}:
        c.execute("ALTER TABLE images ADD COLUMN kind TEXT NOT NULL DEFAULT 'images'")
    c.execute("""UPDATE images SET kind = 'videos' WHERE lower(path) LIKE '%.mp4' OR lower(path) LIKE '%.webm'
                 OR lower(path) LIKE '%.mov' OR lower(path) LIKE '%.mkv'""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_images_kind ON images(profile, kind)")
