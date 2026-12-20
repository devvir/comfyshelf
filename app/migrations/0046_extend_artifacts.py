from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A video kept as an artifact of its extension can go back: where its file was, and its image's job. An
    extension tried again starts from an artifact (submissions.source_artifact)."""
    have = {r[1] for r in c.execute("PRAGMA table_info(artifacts)")}
    for col in ("source_path", "source_job"):
        if col not in have:
            c.execute(f"ALTER TABLE artifacts ADD COLUMN {col} TEXT")
    if "source_artifact" not in {r[1] for r in c.execute("PRAGMA table_info(submissions)")}:
        c.execute("ALTER TABLE submissions ADD COLUMN source_artifact INTEGER")
