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


def directed(c) -> None:
    """What the user says of the movie (brief: its type, look, tone, length...), what happens in each scene, how long it is
    to be and the picture it starts from. What is asked of a language model, several things at a time, and the script as it
    was before each change. official: scenes are told in the video model's own format; the movies there were stay as they are,
    so their videos still fit them."""
    c.execute("ALTER TABLE x_movies ADD COLUMN brief TEXT NOT NULL DEFAULT '{}'")
    c.execute("ALTER TABLE x_movies ADD COLUMN official INTEGER NOT NULL DEFAULT 0")
    c.execute("ALTER TABLE x_movies ADD COLUMN review TEXT")          # what was found when it was looked over: [{scene, wrong, fix}]
    c.execute("ALTER TABLE x_movie_scenes ADD COLUMN about TEXT NOT NULL DEFAULT ''")
    c.execute("ALTER TABLE x_movie_scenes ADD COLUMN seconds REAL")   # as planned
    c.execute("ALTER TABLE x_movie_scenes ADD COLUMN still INTEGER")  # the picture it starts from
    c.execute("""CREATE TABLE x_movie_asks (
        id INTEGER PRIMARY KEY, movie INTEGER NOT NULL, what TEXT NOT NULL, scene INTEGER,  -- id: the writing asked for (writing.ask)
        data TEXT NOT NULL DEFAULT '{}')""")
    c.execute("CREATE INDEX x_movie_asks_movie ON x_movie_asks(movie)")
    c.execute("""CREATE TABLE x_movie_versions (
        id INTEGER PRIMARY KEY, movie INTEGER NOT NULL, at REAL NOT NULL, why TEXT NOT NULL, script TEXT NOT NULL)""")
    c.execute("CREATE INDEX x_movie_versions_movie ON x_movie_versions(movie, id)")
    c.execute("UPDATE x_movies SET writing = NULL, writing_scene = NULL")  # (asks has them from now on)


def people(c) -> None:
    """Who is in each picture a movie is made from (people.py): nobody real, or people who agreed."""
    c.execute("""CREATE TABLE x_movie_people (
        space INTEGER NOT NULL, sha256 TEXT NOT NULL, said TEXT NOT NULL, user INTEGER, at REAL NOT NULL, PRIMARY KEY (space, sha256))""")


def around(c) -> None:
    """Who and what else is in the place of a scene, and what they do meanwhile."""
    c.execute("ALTER TABLE x_movie_scenes ADD COLUMN around TEXT NOT NULL DEFAULT ''")


def before(c) -> None:
    """The job that made the video a scene had before it was made again, so the video is still seen. And what each video was
    made from, noted the way it is from now on (movies.mark_of): those there are count as right, in earlier scripts too.
    How a scene is told is no longer part of that, so the movies from before "directed" are told as well as the others."""
    from . import movies
    c.execute("ALTER TABLE x_movie_scenes ADD COLUMN before TEXT")
    c.execute("UPDATE x_movies SET official = 1 WHERE cast_ NOT LIKE '%<Picture %'")  # (not the films': their people are called "the man in picture 1")
    for m in c.execute("SELECT * FROM x_movies").fetchall():
        for v in c.execute("SELECT id, script FROM x_movie_versions WHERE movie = ?", (m["id"],)).fetchall():
            old = json.loads(v["script"])
            as_then = {**dict(m), **{k: x for k, x in old.items() if k != "scenes"}, "official": 1}
            for s in old["scenes"]:
                if s.get("job"):
                    s["mark"] = movies.mark_of(as_then, {**s, "shots": json.loads(s["shots"])})
            c.execute("UPDATE x_movie_versions SET script = ? WHERE id = ?", (json.dumps(old, ensure_ascii=False, sort_keys=True), v["id"]))
        for s in c.execute("SELECT * FROM x_movie_scenes WHERE movie = ? AND job IS NOT NULL", (m["id"],)).fetchall():
            c.execute("UPDATE x_movie_scenes SET mark = ? WHERE id = ?", (movies.mark_of(m, {**dict(s), "shots": json.loads(s["shots"])}), s["id"]))


def open_(c) -> None:
    """A scene told in its maker's own words (own). What each language model was asked for a movie, kept (its answers are the
    app's: writing.answer). What a new movie starts with, for each space."""
    c.execute("ALTER TABLE x_movie_scenes ADD COLUMN own TEXT")
    c.execute("""CREATE TABLE x_movie_asked (
        id INTEGER PRIMARY KEY, movie INTEGER NOT NULL, what TEXT NOT NULL, scene INTEGER, model TEXT NOT NULL, wish TEXT NOT NULL DEFAULT '', at REAL NOT NULL)""")
    c.execute("CREATE INDEX x_movie_asked_movie ON x_movie_asked(movie, id)")
    c.execute("CREATE TABLE x_movie_defaults (space INTEGER PRIMARY KEY, said TEXT NOT NULL)")


def takes(c) -> None:
    """Every video made for a movie, by the job that made it: a scene's of now, and those before. The movie's own name for what
    its scenes are found by once they are a part of it (own_job), which of them were put there (gathered), and which videos were
    given their tags."""
    c.execute("CREATE TABLE x_movie_takes (job TEXT PRIMARY KEY, movie INTEGER NOT NULL, scene INTEGER NOT NULL, tagged INTEGER NOT NULL DEFAULT 0)")
    c.execute("CREATE INDEX x_movie_takes_movie ON x_movie_takes(movie)")
    for column in ("own_job TEXT", "gathered TEXT", "tagged INTEGER"):
        c.execute(f"ALTER TABLE x_movies ADD COLUMN {column}")
    c.execute("UPDATE x_movies SET own_job = 'movie-' || lower(hex(randomblob(16)))")
    for s in c.execute("SELECT id, movie, job, before FROM x_movie_scenes").fetchall():
        c.executemany("INSERT OR IGNORE INTO x_movie_takes (job, movie, scene) VALUES (?,?,?)", [(j, s[1], s[0]) for j in s[2:4] if j])
    for movie, script in c.execute("SELECT movie, script FROM x_movie_versions").fetchall():
        c.executemany("INSERT OR IGNORE INTO x_movie_takes (job, movie, scene) VALUES (?,?,?)", [(s["job"], movie, s["id"]) for s in json.loads(script)["scenes"] if s.get("job")])


MIGRATIONS = [first, longest, directed, people, around, before, open_, takes]
