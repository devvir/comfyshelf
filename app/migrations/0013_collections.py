from __future__ import annotations

import sqlite3
import time


def up(c: sqlite3.Connection) -> None:
    """Collections move to attribute_values, like tags: a prompt's (its name, the alias column) and an image's own.
    The old columns stay as they were, unused, for one release: an earlier version still finds its collections there."""
    now = time.time()
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT profile, 'collection', 'prompt', hash, alias, coalesce(first_seen, ?) FROM prompts
                 WHERE alias IS NOT NULL AND alias != ''""", (now,))
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT profile, 'collection', 'image', sha256, collection, coalesce(at, ?) FROM image_labels
                 WHERE collection IS NOT NULL AND collection != ''""", (now,))
