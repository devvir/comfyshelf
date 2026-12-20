from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """An Inspect job may check several images (Settings, ComfyUI, Inspect): each image and its checkers' nodes."""
    if "items" not in {r[1] for r in c.execute("PRAGMA table_info(inspect_jobs)")}:
        c.execute("ALTER TABLE inspect_jobs ADD COLUMN items TEXT")
