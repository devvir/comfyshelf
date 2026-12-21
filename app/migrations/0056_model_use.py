from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Every model file the images' workflows loaded, and when it last made an image (app/archive.py, model_use):
    a two-pass job's second model and its LoRAs count as used too. Filled by the background from the images."""
    c.execute("CREATE TABLE IF NOT EXISTS model_use (name TEXT PRIMARY KEY, last REAL NOT NULL)")
