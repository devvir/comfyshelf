"""The tables. A movie's script is one row, its cast and settings as JSON; each scene is a row, since each has a job of
its own."""
from __future__ import annotations

import json


def first(c) -> None:
    c.execute("""CREATE TABLE x_movies (
        id INTEGER PRIMARY KEY, space INTEGER NOT NULL, user INTEGER,
        title TEXT NOT NULL DEFAULT '', story TEXT NOT NULL DEFAULT '', look TEXT NOT NULL DEFAULT '',  -- look: said of every scene
        cast_ TEXT NOT NULL DEFAULT '[]', language TEXT NOT NULL DEFAULT 'en',
        path TEXT NOT NULL DEFAULT '', settings TEXT NOT NULL DEFAULT '{}', music INTEGER NOT NULL DEFAULT 0, keep INTEGER NOT NULL DEFAULT 0,
        writing INTEGER, writing_scene INTEGER, note TEXT,        -- what a language model is writing now (all of it, or a scene), and why the last try gave nothing
        video INTEGER, joined TEXT, error TEXT,                   -- the movie as last joined, from which videos, why it could not be
        rev INTEGER NOT NULL DEFAULT 0, created_at REAL, changed_at REAL)""")
    c.execute("CREATE INDEX x_movies_space ON x_movies(space, changed_at)")
    c.execute("""CREATE TABLE x_movie_scenes (
        id INTEGER PRIMARY KEY, movie INTEGER NOT NULL, n INTEGER NOT NULL, place TEXT NOT NULL DEFAULT '', shots TEXT NOT NULL DEFAULT '[]',
        seed INTEGER NOT NULL, mark TEXT, job TEXT, error TEXT)""")  # mark: what its video was made from; job: what made or makes it
    c.execute("CREATE INDEX x_movie_scenes_movie ON x_movie_scenes(movie, n)")
    c.execute("CREATE INDEX x_movie_scenes_job ON x_movie_scenes(job)")
    if c.execute("SELECT 1 FROM sqlite_master WHERE name = 'films'").fetchone():
        _from_films(c)


def _from_films(c) -> None:
    """Films written in the Scenes window, before this was an extension: each picture is one of the cast, called as the
    scenes call it ("picture 2"), and each scene is one shot."""
    for f in c.execute("SELECT * FROM films").fetchall():
        cast = [{"name": f"picture {k}", "also": [f"<Picture {k}>"], "what": "", "look": "", "voice": "", "picture": p} for k, p in enumerate(json.loads(f["pictures"]), 1)]
        c.execute("""INSERT INTO x_movies (id, space, user, title, look, cast_, path, settings, music, keep, video, joined, error, created_at, changed_at)
                     VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (f["id"], f["profile"], f["user"], f["title"], f["common"], json.dumps(cast), f["path"], f["settings"],
                                                               f["music"], f["keep"], f["video"], f["joined"], f["error"], f["created_at"], f["changed_at"]))
        for s in c.execute("SELECT * FROM film_scenes WHERE film = ?", (f["id"],)).fetchall():
            c.execute("INSERT INTO x_movie_scenes (id, movie, n, shots, seed, job, error) VALUES (?,?,?,?,?,?,?)",
                      (s["id"], f["id"], s["n"], json.dumps([{"text": s["prompt"], "seconds": s["seconds"], "fixed": True}]), s["seed"], s["job"], s["error"]))
    c.execute("DROP TABLE film_scenes")
    c.execute("DROP TABLE films")


def longest(c) -> None:
    """How long a scene of the movie may be, in seconds."""
    c.execute("ALTER TABLE x_movies ADD COLUMN longest REAL NOT NULL DEFAULT 15")


MIGRATIONS = [first, longest]
