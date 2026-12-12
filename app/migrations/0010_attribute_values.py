from __future__ import annotations

from ..attributes import storage
import sqlite3
import time
from ..db import run


def up(c: sqlite3.Connection) -> None:
    """Attributes people give are kept in one table (app/attributes/storage.py). Tags move there: a prompt's, and an
    image's own (an own empty list: its "none"). The old columns stay as they were, unused, for one release: an
    earlier version still finds its tags there."""
    run(c, storage.TABLE)
    now = time.time()
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT p.profile, 'tags', 'prompt', p.hash, j.value, ? FROM prompts p, json_each(coalesce(p.tags, '[]')) j
                 WHERE json_valid(coalesce(p.tags, '[]'))""", (now,))
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT l.profile, 'tags', 'image', l.sha256, j.value, coalesce(l.at, ?) FROM image_labels l, json_each(l.tags) j
                 WHERE l.tags IS NOT NULL AND json_valid(l.tags)""", (now,))
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT l.profile, 'tags', 'image', l.sha256, NULL, coalesce(l.at, ?) FROM image_labels l
                 WHERE l.tags IS NOT NULL AND json_valid(l.tags) AND json_array_length(l.tags) = 0""", (now,))
