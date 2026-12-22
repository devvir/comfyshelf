from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """When ComfyShelf first found each model in a main (app/archive.py, model_seen): a model counts as new from
    then, whatever its file's date, so a model just copied in is not pushed out before it can be used."""
    c.execute("CREATE TABLE IF NOT EXISTS model_seen (name TEXT PRIMARY KEY, first REAL NOT NULL)")
