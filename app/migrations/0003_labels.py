from __future__ import annotations

import json
import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Collections and tags (labels.py): aliases are collections; an alias's parts its first tags."""
    from .. import labels
    for table, col in (("prompts", "tags"), ("submissions", "labels")):
        if col not in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {col} TEXT")
    c.execute("CREATE TABLE IF NOT EXISTS image_labels (sha256 TEXT PRIMARY KEY, collection TEXT, tags TEXT, at REAL)")
    for h, a in c.execute("SELECT hash, alias FROM prompts WHERE alias IS NOT NULL AND alias != ''").fetchall():
        c.execute("UPDATE prompts SET tags = ? WHERE hash = ?", (json.dumps(labels.from_alias(a)), h))
