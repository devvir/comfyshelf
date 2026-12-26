"""Movies kept, made and joined (server/movies.py), over the app: each scene is a job of its own, joined once all are there."""
from __future__ import annotations

import json
import time

import pytest

PATH = "local:shelf/Video/h3_reference_to_video.json"
QUIET = " No background music."


@pytest.fixture
def app(monkeypatch, tmp_path):
    """The app over a library of its own, with the workers this is about run by hand and the queue paused."""
    from fastapi.testclient import TestClient

    import app.web as web
    from app import comfy, context, db, extensions, orders, prefs
    from app.background import orders as order_worker
    from app.routes import applying
    from tests import test_web as T
    from tests.fake_comfy import FakeComfy
    from tests.samples import make_demo
    shared = context.settings.db_path
    make_demo(tmp_path / "images")
    monkeypatch.setattr(context.settings, "scan_dirs", [tmp_path / "images"])
    monkeypatch.setattr(context.settings, "data_dir", tmp_path)
    db._local.__dict__.clear()
    db.init(context.settings.db_path)
    prefs.forget()
    fc = FakeComfy(tmp_path / "images" / ".staging")
    srv = fc.serve()
    monkeypatch.setattr(context, "comfy_client", comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}"))
    monkeypatch.setattr(applying.graph_mod, "check", lambda job, defs: [])  # an engine with H3
    movies = next(e for e in extensions.every() if e.id == "movies").code.movies
    from app.extensions import tables
    tables.migrate(next(e for e in extensions.every() if e.id == "movies"))
    monkeypatch.setattr(order_worker.worker, "_fn", lambda: None)
    monkeypatch.setattr(orders, "wake", lambda: None)
    monkeypatch.setattr(movies.joiner, "_fn", lambda: None)
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan")
        T._wait(c)
        c.put("/api/queue/paused", json={"paused": True})
        c.pictures = [i["id"] for i in c.get("/api/images", params={"limit": 500, "kind": "images"}).json()["items"]][:3]
        c.folder, c.movies = tmp_path / "images", movies
        yield c
        c.post("/api/queue/clear")
    srv.shutdown()
    db._local.__dict__.clear()
    db.init(shared)
    prefs.forget()


def _cast(c):
    of = lambda name, what, k, **o: {"name": name, "what": what, "picture": c.pictures[k], **o}  # noqa: E731
    return [of("George", "man", 0), of("the cafe", "place", 1), of("Paula", "woman", 2, voice="low")]


def _scene(place, *shots, **over):
    return {"place": place, "shots": [{"text": t, "seconds": s, "fixed": True} for t, s in shots], **over}


SCENES = [_scene("", ("Wide shot. George opens the door.", 5)), _scene("The cafe, inside", ("Close-up of Paula. She looks up.", 3), ("George sits down.", 3.5)), _scene("", ("Paula laughs.", 5))]


def _movie(c, **over):
    m = c.post("/api/x/movies/movies", json={"title": "Coffee: a film", "path": PATH}).json()
    return _save(c, m, cast=_cast(c), look="35mm film", scenes=SCENES, **over)


def _save(c, m, **over):
    keys = ("rev", "title", "story", "look", "language", "cast", "path", "settings", "music", "keep", "scenes")
    r = c.put(f"/api/x/movies/movies/{m['id']}", json={**{k: m[k] for k in keys}, **over})
    assert r.status_code == 200, r.json()
    return r.json()


def _get(c, m):
    return c.get(f"/api/x/movies/movies/{m['id']}").json()


def _make(c, m, **body):
    r = c.post(f"/api/x/movies/movies/{m['id']}/make", json=body)
    assert r.status_code == 200, r.json()
    return r.json()


def _queue():
    from app import db, orders
    while orders.round(db.connect()):
        pass


def _states(m):
    return [s["state"] for s in m["scenes"]]


def _jobs(c, m):
    return [s["job"] for s in _get(c, m)["scenes"]]


def _made(c, jobs):
    """These jobs' videos, in the gallery as the engine would have made them."""
    from app import arrival, db, events, hashes, users
    from app.jobqueue import graph_of
    from tests.samples import write_mp4
    con = db.connect()
    for k, job in enumerate(jobs):
        path = write_mp4(c.folder / f"scene{k}~{job[:8]}_00001_.mp4", graph_of(con, job), frames=6 + k)
        con.execute("UPDATE queue SET state = 'done', finished_at = ? WHERE id = ?", (time.time(), job))
        told = events.Batch()
        iid, _ = arrival.new_image(con, path, hashes.of_file(path), path.stat(), users.ROOT_PROFILE, told)
        con.execute("UPDATE images SET job = ? WHERE id = ?", (job, iid))
        con.commit()
        told.flush()
    events.drain()


def test_each_scene_is_a_job_made_from_the_pictures_of_who_is_in_it(app):
    from app import db, jobqueue
    c = app
    m = _movie(c)
    assert _states(m) == ["none"] * 3 and m["to_make"] == 3  # written and saved: nothing is made until it is asked for
    r = _make(c, m)
    assert r["queued"]["adding"] == 3 and _states(r["movie"]) == ["adding"] * 3
    _queue()
    assert _states(_get(c, m)) == ["waiting"] * 3
    con, told = db.connect(), []
    for job in _jobs(c, m):
        g = jobqueue.graph_of(con, job)
        row = con.execute("SELECT task, inputs FROM queue WHERE id = ?", (job,)).fetchone()
        text = next(n["inputs"]["value"] for n in g.values() if n["class_type"] == "PrimitiveStringMultiline")
        seconds = next(n["inputs"]["value"] for n in g.values() if n["class_type"] == "PrimitiveFloat")
        told.append((row["task"], [name.removeprefix("shelf-").split(".")[0] for _, name in json.loads(row["inputs"])], text, seconds))
    sha = [con.execute("SELECT sha256 FROM images WHERE id = ?", (i,)).fetchone()[0][:16] for i in c.pictures]
    assert told == [
        ("Scene 1 · Coffee: a film", [sha[0]], "35mm film. Wide shot. The man in <Picture 1> opens the door." + QUIET, 5),
        ("Scene 2 · Coffee: a film", sha, "35mm film. The place in <Picture 2>, inside. Close-up of the woman in <Picture 3>. She looks up. At 3 seconds the camera cuts to another shot. The man in <Picture 1> sits down." + QUIET, 6.5),
        ("Scene 3 · Coffee: a film", [sha[2]], "35mm film. The woman in <Picture 1> laughs." + QUIET, 5)]


def test_only_the_part_of_a_picture_that_is_somebody_goes_to_the_model(app):
    """Two people of one picture: each is given as a picture of their own, and the picture itself is not changed."""
    from io import BytesIO

    from PIL import Image

    from app import db, jobqueue
    c, con = app, db.connect()
    m = _movie(c)
    one = c.pictures[0]
    path = con.execute("SELECT path FROM images WHERE id = ?", (one,)).fetchone()[0]
    before, (w, h) = open(path, "rb").read(), Image.open(path).size
    made = _save(c, m, cast=[{"name": "Paula", "what": "woman", "picture": one, "box": [0, 0, 0.5, 1]}, {"name": "George", "what": "man", "picture": one, "box": [0.5, 0.25, 0.9, 0.5]}],
                 scenes=[_scene("", ("Paula looks at George.", 5))])
    assert [x["box"] for x in made["cast"]] == [[0, 0, 0.5, 1], [0.5, 0.25, 0.5, 0.5]]  # kept inside the picture
    face = c.get(made["cast"][1]["thumb"])
    assert face.headers["content-type"] == "image/webp" and abs(Image.open(BytesIO(face.content)).size[0] / Image.open(BytesIO(face.content)).size[1] - w / h) < 0.05
    _make(c, made)
    _queue()
    job = _jobs(c, m)[0]
    inputs = json.loads(con.execute("SELECT inputs FROM queue WHERE id = ?", (job,)).fetchone()[0])
    assert [Image.open(p).size for p, _ in inputs] == [(w // 2, h), (w // 2, h // 2)] and len({name for _, name in inputs}) == 2
    loaded = [n["inputs"]["image"] for n in jobqueue.graph_of(con, job).values() if n["class_type"] == "LoadImage"]
    assert sorted(loaded) == sorted(name for _, name in inputs)
    assert open(path, "rb").read() == before
    # another part of it: that scene is to be made again
    moved = _save(c, _get(c, m), cast=[{**made["cast"][0], "box": [0, 0, 0.4, 1]}, made["cast"][1]])
    assert moved["scenes"][0]["stale"] and moved["to_make"] == 1
    # old cuts go, except those a job still needs
    from app import context, cutting
    import os
    cuts = sorted((context.settings.data_dir / "cuts").iterdir())
    spare = cuts[0].with_name("spare.png")
    spare.write_bytes(b"x")
    for f in (*cuts, spare):
        os.utime(f, (1, 1))
    cutting.sweep(con, context.settings.data_dir)
    assert sorted((context.settings.data_dir / "cuts").iterdir()) == cuts
    assert c.get(f"/api/x/movies/faces/{one}?box=1,2").status_code == 422


def test_it_is_joined_once_every_scene_is_there_and_only_what_changed_is_made_again(app):
    from app import db, events, media
    c, tick = app, app.movies.tick
    m = _movie(c)
    _make(c, m)
    _queue()
    first = _jobs(c, m)
    _made(c, first[:2])
    tick()
    m = _get(c, m)
    assert m["video"] is None and _states(m) == ["done", "done", "waiting"]
    _made(c, first[2:])
    assert _get(c, m)["joining"]
    tick()
    m = _get(c, m)
    assert (m["error"], m["joining"], _states(m), m["to_make"]) == (None, False, ["done"] * 3, 0) and m["video"]
    made = c.get(f"/api/images/{m['video']['id']}").json()
    assert made["full_path"].endswith("Coffee a film.mp4") and media.timing(made["full_path"])[1] == 6 + 7 + 6
    assert "[Scene 1]" in made["positive"] and "Paula laughs." in made["positive"]  # described by its script
    videos = c.get("/api/x/movies/videos").json()
    assert videos == {str(m["video"]["id"]): m["id"], **{str(s["video"]["id"]): m["id"] for s in m["scenes"]}}
    assert {k: c.get("/api/x/movies/movies").json()[0][k] for k in ("id", "title", "scenes", "done", "video")} == {"id": m["id"], "title": "Coffee: a film", "scenes": 3, "done": 3, "video": m["video"]["id"]}
    tick()
    assert _get(c, m)["video"]["id"] == m["video"]["id"]  # nothing new: not joined again
    # a name changed where it makes no difference to what the model reads: every video is still right
    renamed = _save(c, m, cast=[{**x, "name": "Anna"} if x["name"] == "Paula" else x for x in m["cast"]], scenes=json.loads(json.dumps(m["scenes"]).replace("Paula", "Anna")))
    assert renamed["to_make"] == 0
    # one scene changed, a new one put first: two to make, the others keep theirs; the movie before goes to the trash
    m = _save(c, renamed, scenes=[_scene("", ("The cafe from the street.", 5)), renamed["scenes"][0], {**renamed["scenes"][1], "place": "Outside"}, renamed["scenes"][2]])
    assert m["to_make"] == 2 and [s["stale"] for s in m["scenes"]] == [False, False, True, False]
    assert _make(c, m)["queued"]["adding"] == 2
    _queue()
    new = _jobs(c, m)
    assert not [x['error'] for x in _get(c, m)['scenes'] if x['error']]
    assert (new[1], new[3]) == (first[0], first[2]) and not {new[0], new[2]} & set(first)
    _made(c, [new[0], new[2]])
    tick()
    events.drain()
    after = _get(c, m)
    assert after["video"]["id"] != m["video"]["id"]
    trashed = lambda i: db.connect().execute("SELECT trashed FROM images WHERE id = ?", (i,)).fetchone()[0]  # noqa: E731
    assert trashed(m["video"]["id"])
    # asked for again with nothing changed: nothing; one scene asked for by name: another seed
    assert _make(c, m)["queued"]["adding"] == 0
    assert _make(c, m, again=[after["scenes"][1]["id"]])["queued"]["sent"] == 1
    _made(c, [_jobs(c, m)[1]])
    tick()
    # another order alone: joined again from the same videos; the one before kept, as asked
    m = after = _get(c, m)
    turned = _save(c, m, keep=True, scenes=[m["scenes"][3], m["scenes"][0]])
    assert turned["joining"] and turned["to_make"] == 0
    tick()
    last = _get(c, m)
    assert last["video"]["id"] != after["video"]["id"] and not trashed(after["video"]["id"])
    # deleted: its videos stay
    assert c.delete(f"/api/x/movies/movies/{m['id']}").json()["ok"] and c.get(f"/api/x/movies/movies/{m['id']}").status_code == 404
    assert c.get("/api/x/movies/videos").json() == {} and not trashed(last["video"]["id"])


def test_a_scene_filed_into_its_folder_as_the_movie_is_joined_is_found_where_it_went(app, monkeypatch):
    from app import db
    from app.extension import library
    c = app
    m = _movie(c)
    _make(c, m)
    _queue()
    _made(c, _jobs(c, m))
    first, real = _get(c, m)["scenes"][0]["video"]["id"], library.metadata
    con = db.connect()

    def moves(path, text):  # its file moves between being looked up and being read
        from pathlib import Path
        monkeypatch.setattr(library, "metadata", staticmethod(real))
        to = Path(path).with_name("filed.mp4")
        Path(path).rename(to)
        con.execute("UPDATE images SET path = ? WHERE id = ?", (str(to), first))
        con.commit()
        return real(path, text)
    monkeypatch.setattr(library, "metadata", staticmethod(moves))
    c.movies.tick()
    now = _get(c, m)
    assert now["error"] is None and now["video"]


def test_a_scene_taken_out_leaves_the_queue_and_a_cancelled_or_failed_one_is_made_again(app):
    from app import db
    c = app
    m = _movie(c)
    _make(c, m)
    _queue()
    a, b, d = _jobs(c, m)
    con = db.connect()
    con.execute("UPDATE queue SET state = 'failed', error = 'Out of memory' WHERE id = ?", (b,))
    con.commit()
    c.post("/api/queue/cancel", json={"ids": [d]})
    now = _get(c, m)
    assert [(s["state"], s["error"]) for s in now["scenes"]] == [("waiting", None), ("failed", "Out of memory"), ("none", None)] and now["to_make"] == 2
    left = _save(c, now, scenes=now["scenes"][1:])
    assert con.execute("SELECT state FROM queue WHERE id = ?", (a,)).fetchone()[0] == "cancelled"
    assert _make(c, left)["queued"]["adding"] == 2


def test_what_is_wrong_is_said_and_nothing_is_queued(app):
    c = app
    m = _movie(c)
    say = lambda **over: c.post(f"/api/x/movies/movies/{_save(c, _get(c, m), **over)['id']}/make", json={}).json()["detail"]  # noqa: E731
    assert say(scenes=[]) == "Write a scene first."
    assert say(scenes=[SCENES[0], _scene("", ("A dog runs.", 5))]).startswith("Scene 2 names nobody with a picture.")
    assert say(scenes=[_scene("", ("George waits.", 16))]) == "Scene 1 lasts 16 seconds. A scene of this movie can last 15."
    assert say(scenes=SCENES, path="local:shelf/Video/h3_first_last_frame.json") == "This template does not make scenes."
    assert say(path=PATH, cast=[{**_cast(c)[0], "picture": 999_999}, *_cast(c)[1:]]) == "A picture of somebody in scene 1 is no longer in the gallery."
    stale = c.put(f"/api/x/movies/movies/{m['id']}", json={"rev": 0, "scenes": []})
    assert stale.status_code == 409 and len(_get(c, m)["scenes"]) == 3


def _answers(c, m, text):
    """The language model's answer to what the movie asked."""
    from app import db, events, prompting
    con = db.connect()
    job = con.execute("SELECT r.job FROM prompt_rewrites r JOIN x_movies m ON m.writing = r.id WHERE m.id = ?", (m["id"],)).fetchone()[0]
    prompting.finished(con, job, "done", {"3": {"text": [text]}}, None)
    con.commit()
    c.movies.tick()
    events.drain()


def test_a_story_becomes_scenes_and_shots_and_a_scene_can_be_written_again(app, monkeypatch):
    from app import db, jobqueue
    from app.extension import writing
    c, words = app, "The cafe at dusk. Paula looks at George. George pretends not to notice. Then John enters."
    m = _movie(c, story=words, language="story")
    monkeypatch.setattr(writing, "models", staticmethod(lambda: [{"file": "big.safetensors", "type": "minimax", "here": False}, {"file": "small.safetensors", "type": "qwen_image", "here": True}]))
    r = c.post(f"/api/x/movies/movies/{m['id']}/direct", json={})
    assert r.json()["writing"]["scene"] is None and r.json()["writing"]["job"]
    assert c.post(f"/api/x/movies/movies/{m['id']}/direct", json={}).json()["detail"] == "This movie is being written already."
    con = db.connect()
    job = con.execute("SELECT job FROM prompt_rewrites ORDER BY id DESC LIMIT 1").fetchone()[0]
    g = json.dumps(jobqueue.graph_of(con, job), ensure_ascii=False)
    assert "small.safetensors" in g and words in g and "- Paula: woman" in g and "Every scene names at least one of these: George, the cafe, Paula." in g
    _answers(c, m, "PERSON: John, man, tall, in a grey suit\nSCENE: The cafe, at dusk\nSHOT 4s: Wide shot. Paula looks at George.\nSHOT 2s: Close-up of George.\nSCENE: The cafe, at the door\nSHOT 5s: John enters.")
    m = _get(c, m)
    assert m["writing"] is None and m["note"] is None and [x["name"] for x in m["cast"]] == ["George", "the cafe", "Paula", "John"]
    assert [(s["place"], [(x["seconds"], x["text"]) for x in s["shots"]]) for s in m["scenes"]] == [
        ("The cafe, at dusk", [(4, "Wide shot. Paula looks at George."), (2, "Close-up of George.")]), ("The cafe, at the door", [(5, "John enters.")])]
    assert m["scenes"][1]["told"] == "35mm film. The place in picture 1, at the door. The man (tall, in a grey suit) enters." + QUIET
    # one scene again: it alone changes, and the language model is given it as it is
    first, second = m["scenes"]
    c.post(f"/api/x/movies/movies/{m['id']}/direct", json={"scene": second["id"], "wish": "make it tense"})
    _answers(c, m, "SCENE: The cafe, at the door\nSHOT 3s: Close-up of the handle.\nSHOT 4s: John enters slowly.")
    m = _get(c, m)
    assert [s["id"] for s in m["scenes"]] == [first["id"], second["id"]] and [x["seconds"] for x in m["scenes"][1]["shots"]] == [3, 4]
    # an answer that is no script changes nothing, and says so
    c.post(f"/api/x/movies/movies/{m['id']}/direct", json={})
    _answers(c, m, "Sorry, I cannot.")
    now = _get(c, m)
    assert now["note"] == "The language model's answer was not a script. Try again." and now["scenes"] == m["scenes"]


def test_a_story_without_a_language_model_says_which_is_needed(app, monkeypatch):
    from app.extension import writing
    m = _movie(app, story="A story.")
    monkeypatch.setattr(writing, "models", staticmethod(lambda: [{"file": "big.safetensors", "type": "minimax", "here": False}]))
    assert app.post(f"/api/x/movies/movies/{m['id']}/direct", json={}).json()["detail"] == "Writing scenes needs a language model, such as big.safetensors."


def test_films_of_the_scenes_window_are_movies_and_keep_their_videos(app):
    """A database that had films (app/migrations/0085): each comes over as it was, and nothing of it is made again."""
    from app import db, users
    c = app
    tables = c.movies.__package__
    MIGRATIONS = __import__("sys").modules[f"{tables}.tables"].MIGRATIONS
    from app.migrations import steps
    con = db.connect()
    con.execute("DROP TABLE x_movies")
    con.execute("DROP TABLE x_movie_scenes")
    steps()[84](con)
    con.execute("INSERT INTO films (id, profile, title, path, pictures, common, settings) VALUES (4, ?, 'Old', ?, ?, 'Night.', '{}')", (users.ROOT_PROFILE, PATH, json.dumps(c.pictures)))
    con.execute("INSERT INTO film_scenes (film, n, prompt, seconds, seed, job) VALUES (4, 1, 'The man in picture 3 waves.', 6.5, 9, 'j1'), (4, 2, 'Picture 1 falls.', 5, 9, NULL)")
    steps()[85](con)
    con.commit()
    for step in MIGRATIONS:
        step(con)
    con.commit()
    m = c.get("/api/x/movies/movies/4").json()
    assert [s["told"] for s in m["scenes"]] == ["Night. The man in picture 1 waves." + QUIET, "Night. Picture 1 falls." + QUIET]
    assert [(s["seconds"], s["stale"]) for s in m["scenes"]] == [(6.5, False), (5, False)]
    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name LIKE 'film%'").fetchall()


def test_every_template_that_makes_scenes_does_with_any_number_of_pictures():
    """Its spec says scenes: it is built for one picture to the most it takes, with the settings a scene gives it."""
    from app import templates
    from app.routes import applying
    from tests.test_templates import DEFS
    from tools import templates as builder
    paths = [t["path"] for g in templates.index() for t in g["templates"] if t.get("scenes")]
    assert len(paths) >= 2 and PATH in paths
    for path in paths:
        wf, kind = applying._template(path)
        both = applying._together(wf)
        assert kind == "images" and both["tag"], path
        for n in (1, both["max"]):
            made = builder.build(wf["extra"]["shelf"]["spec"], DEFS, pictures=n)[1]
            assert sum(x["type"] == "LoadImage" for x in made["nodes"]) == n, (path, n)
            assert {"Prompt", "Seconds"} <= {s["name"] for s in applying._settings(made, DEFS)}, (path, n)
