from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Films: scripts of several scenes, each made by a job of its own, and joined (app/films.py)."""
    c.execute("""CREATE TABLE IF NOT EXISTS films (
        id INTEGER PRIMARY KEY, profile INTEGER NOT NULL, user INTEGER, title TEXT NOT NULL DEFAULT '', path TEXT NOT NULL, pictures TEXT NOT NULL,
        common TEXT NOT NULL DEFAULT '', music INTEGER NOT NULL DEFAULT 0, settings TEXT NOT NULL DEFAULT '{}', keep INTEGER NOT NULL DEFAULT 0,
        video INTEGER, joined TEXT, error TEXT, created_at REAL, changed_at REAL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS film_scenes (
        id INTEGER PRIMARY KEY, film INTEGER NOT NULL, n INTEGER NOT NULL, prompt TEXT NOT NULL, seconds REAL NOT NULL, seed INTEGER NOT NULL,
        mark TEXT, job TEXT, error TEXT)""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_film_scenes ON film_scenes(film, n)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_film_scenes_job ON film_scenes(job)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_films_video ON films(video)")
