from __future__ import annotations

import sqlite3

from ..db import SCHEMA, run


def up(c: sqlite3.Connection) -> None:
    """The models folder's files by content, and what a model site said about them."""
    run(c, SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS model_files ("):])
