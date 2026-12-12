from __future__ import annotations

import sqlite3

from ..db import SCHEMA, run


def up(c: sqlite3.Connection) -> None:
    """Names, collections and tags belong to a space: a prompt and an image's own labels are kept per space.
    What there was goes to every space that has that prompt's (that file's) images, and to root's."""
    if "profile" in {r[1] for r in c.execute("PRAGMA table_info(prompts)")}:
        return
    c.execute("DROP INDEX IF EXISTS ix_prompts_alias")
    c.execute("ALTER TABLE prompts RENAME TO prompts_old")
    c.execute("ALTER TABLE image_labels RENAME TO image_labels_old")
    run(c, SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS prompts ("):SCHEMA.index("CREATE TABLE IF NOT EXISTS aliases (")])
    c.execute("""INSERT OR IGNORE INTO prompts (profile, hash, text, negative, alias, first_seen, tags)
                 SELECT s.profile, o.hash, o.text, o.negative, o.alias, o.first_seen, o.tags FROM prompts_old o
                 JOIN (SELECT DISTINCT profile, prompt_hash FROM images WHERE prompt_hash IS NOT NULL
                       UNION SELECT 0, hash FROM prompts_old) s ON s.prompt_hash = o.hash""")
    c.execute("""INSERT OR IGNORE INTO image_labels (profile, sha256, collection, tags, at)
                 SELECT s.profile, o.sha256, o.collection, o.tags, o.at FROM image_labels_old o
                 JOIN (SELECT DISTINCT profile, sha256 FROM images UNION SELECT 0, sha256 FROM image_labels_old) s ON s.sha256 = o.sha256""")
    c.execute("DROP TABLE prompts_old")
    c.execute("DROP TABLE image_labels_old")
