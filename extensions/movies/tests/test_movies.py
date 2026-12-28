"""Movies kept, made and joined (server/movies.py), over the app: each scene is a job of its own, joined once all are there."""
from __future__ import annotations

import json
import time

import pytest

PATH = "local:shelf/Video/h3_reference_to_video.json"
QUIET = " There is no background music."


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


def _known(c, id):
    """It is said who is in the tests' pictures."""
    for p in c.pictures:
        assert c.post(f"/api/x/movies/movies/{id}/people/{p}", json={"said": "nobody"}).status_code == 200


def _movie(c, known=True, **over):
    m = c.post("/api/x/movies/movies", json={"title": "Coffee: a film", "path": PATH}).json()
    if known:
        _known(c, m["id"])
    return _save(c, m, **{"cast": _cast(c), "look": "35mm film", "scenes": SCENES, "official": False, "brief": {**m["brief"], "rules": ""}, **over})  # (told in plain sentences: how each model is told is test_script's)


def _save(c, m, **over):
    keys = ("rev", "title", "story", "look", "language", "cast", "path", "settings", "music", "keep", "brief", "official", "longest", "scenes")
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
        ("Scene 1 · Coffee: a film", [sha[0]], "35mm film. Wide shot. The man in <Picture 1> opens the door. Nobody speaks." + QUIET, 5),
        ("Scene 2 · Coffee: a film", sha, "35mm film. The place in <Picture 2>, inside. Close-up of the woman in <Picture 3>. She looks up. At 3 seconds the camera cuts to another view in the same place. The place in <Picture 2>, inside. The woman in <Picture 3> is still there, where they were. The man in <Picture 1> sits down. Nobody speaks." + QUIET, 6.5),
        ("Scene 3 · Coffee: a film", [sha[2]], "35mm film. The woman in <Picture 1> laughs. Nobody speaks." + QUIET, 5)]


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
    assert videos == {"of": {str(m["video"]["id"]): m["id"]}, "open": []} and all(s["video"]["artifact"] for s in m["scenes"])  # the scenes are a part of it now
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
    assert c.get("/api/x/movies/videos").json() == {"of": {}, "open": []} and not trashed(last["video"]["id"])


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
    assert say(scenes=[_scene("", ("George waits.", 16))]) == "Scene 1 lasts 16 seconds. A scene of this movie can last 15."
    assert say(scenes=[_scene("", ("", 5))]) == "Scene 1 has no shots yet."
    assert say(scenes=SCENES, path="local:shelf/Video/h3_first_last_frame.json") == "This template does not make scenes."
    assert say(path=PATH, cast=[{**_cast(c)[0], "picture": 999_999}, *_cast(c)[1:]]) == "A picture of scene 1 is no longer in the gallery."
    stale = c.put(f"/api/x/movies/movies/{m['id']}", json={"rev": 0, "scenes": []})
    assert stale.status_code == 409 and len(_get(c, m)["scenes"]) == 3


MODELS = [{"file": "big.safetensors", "type": "minimax", "here": False, "size": 32}, {"file": "small.safetensors", "type": "qwen_image", "here": True, "size": 4}]


@pytest.fixture
def writes(app, monkeypatch):
    """The movie asked for something, and what the language model answers to what is on its way, in the order asked."""
    from app import db, events, jobqueue, prompting
    from app.extension import writing
    c = app
    monkeypatch.setattr(writing, "models", staticmethod(lambda: MODELS))
    writer = __import__("sys").modules[c.movies.__name__.replace(".movies.movies", ".movies.writer")]
    monkeypatch.setattr(writer.catcher, "_fn", lambda: None)

    class It:
        @staticmethod
        def ask(m, what="movie", **o):
            r = c.post(f"/api/x/movies/movies/{m['id']}/direct", json={"what": what, **o})
            return r.json() if r.status_code == 200 else r.json()["detail"]

        @staticmethod
        def told(k=0):
            """What was asked of the language model, the k-th of those on their way."""
            con = db.connect()
            job = con.execute("SELECT r.job FROM prompt_rewrites r JOIN x_movie_asks a ON a.id = r.id ORDER BY r.id").fetchall()[k][0]
            return "\n".join(str(v) for n in jobqueue.graph_of(con, job).values() for v in n["inputs"].values())

        @staticmethod
        def answer(m, *texts):
            con = db.connect()
            jobs = [r[0] for r in con.execute("SELECT r.job FROM prompt_rewrites r JOIN x_movie_asks a ON a.id = r.id WHERE a.movie = ? ORDER BY r.id", (m["id"],))]
            for job, text in zip(jobs, texts):
                prompting.finished(con, job, "done", {"3": {"text": [text]}}, None)
                con.commit()
                writer.tick()
            events.drain()
            return _get(c, m)
    return It


STORY = "The cafe at dusk. Paula looks at George. George pretends not to notice. Then John enters."
PLAN = """TITLE: Late
PERSON: John | man | tall, in a grey suit | deep
SCENE 8s: The cafe, at dusk | Paula looks at George, who pretends not to notice.
SCENE 6s: The cafe, at the door | John enters."""


def test_a_story_is_planned_then_each_scene_is_written_on_its_own(app, writes):
    c = app
    m = _movie(c, story=STORY, language="story", title="", brief={"kind": "soap", "tone": "over the top", "seconds": 14}, scenes=[])
    r = writes.ask(m)
    assert [(a["what"], a["scene"]) for a in r["asks"]] == [("movie", None)] and r["note"] is None
    assert writes.ask(m) == "This movie is being written already."
    asked = writes.told()
    assert "small.safetensors" in asked and STORY in asked and "- Paula: woman (has a picture)" in asked and "Type of movie: Soap opera\nSecrets" in asked and "over the top" in asked and "about 14 seconds" in asked
    m = writes.answer(m, PLAN)
    assert m["title"] == "Late" and [(x["name"], x["voice"]) for x in m["cast"]][-1] == ("John", "deep")
    assert [(s["place"], s["about"], s["planned"], s["shots"]) for s in m["scenes"]] == [
        ("The cafe, at dusk", "Paula looks at George, who pretends not to notice.", 8, []), ("The cafe, at the door", "John enters.", 6, [])]
    assert [(a["what"], a["scene"]) for a in m["asks"]] == [("scene", s["id"]) for s in m["scenes"]]  # both on their way together
    assert "Write scene 2: The cafe, at the door | John enters." in writes.told(1) and "1. The cafe, at dusk | Paula looks" in writes.told(1)
    # in the queue they are the movie's, not seven jobs called "Prompt helper", and wait in the order of the scenes
    from app import db
    ids = [a["id"] for a in m["asks"]]
    line = [db.connect().execute("SELECT q.task, q.position, q.state FROM prompt_rewrites p JOIN queue q ON q.id = p.job WHERE p.id = ?", (i,)).fetchone() for i in ids]
    assert [r["task"] for r in line] == ["Movie · Scene", "Movie · Scene"] and (line[0]["position"] < line[1]["position"] or line[0]["state"] != "waiting")  # (the first before the second, unless it is being written already)
    # what is changed by hand while they come stays
    m = _save(c, m, look="black and white")
    m = writes.answer(m, "AROUND: two waiters pass\nSHOT 4s | wide shot | Paula looks at George. | cups\nSHOT 3s | close-up, push in | George looks away.", "SHOT 5s | medium shot, low angle | John enters.")
    assert m["asks"] == [] and m["look"] == "black and white" and m["note"] is None
    one, two = m["scenes"]
    assert one["around"] == "two waiters pass" and one["told"].count("Two waiters pass.") == 2  # (said again after the cut)
    assert [(x["size"], x["text"], x["seconds"], x.get("sound", "")) for x in one["shots"]] == [("wide", "Paula looks at George.", 4, "cups"), ("close", "George looks away.", 3, "")]
    assert "A close-up" not in one["told"] and "the camera cuts to a close-up in the same place. " in one["told"] and "Two waiters pass. The man in picture 1 looks away. The camera slowly pushes in." in one["told"] and two["shots"][0]["angle"] == "low"


def test_only_the_plan_then_the_shots_of_the_scenes_without_any(app, writes):
    m = _movie(app, story=STORY, scenes=[])
    writes.ask(m, "plan")
    m = writes.answer(m, PLAN)
    assert len(m["scenes"]) == 2 and m["asks"] == [] and m["scenes"][0]["problem"] == "Scene 1 has no shots yet."
    m = _save(app, m, scenes=[{**m["scenes"][0], "shots": [{"text": "Paula waits."}]}, m["scenes"][1]])
    m = writes.ask(m, "shots")
    assert [a["scene"] for a in m["asks"]] == [m["scenes"][1]["id"]]
    m = writes.answer(m, "SHOT 5s | John enters.")
    assert writes.ask(m, "shots") == "Every scene has its shots."


def test_one_scene_again_while_another_is_written_and_undone(app, writes):
    c = app
    m = _movie(c)
    a, b, _ = m["scenes"]
    writes.ask(m, "scene", scene=b["id"], wish="make it tense")
    assert "leave the rest as it is: make it tense" in writes.told() and "SHOT 3s |  | Close-up of Paula. She looks up." in writes.told()
    assert writes.ask(m, "scene", scene=b["id"]) == "This movie is being written already."
    assert len(writes.ask(m, "scene", scene=a["id"], wish="shorter")["asks"]) == 2
    m = writes.answer(m, "SHOT 3s | extreme close-up | Paula's eyes.\nSHOT 4s | wide shot | George drops the cup. | a crash")
    assert [x["text"] for x in m["scenes"][1]["shots"]] == ["Paula's eyes.", "George drops the cup."] and m["scenes"][1]["id"] == b["id"] and m["back"] == "Before scene 2 was written again"
    m = c.post(f"/api/x/movies/movies/{m['id']}/back", json={}).json()
    assert m["asks"] == [] and [s["shots"] for s in m["scenes"]] == [s["shots"] for s in _movie(c)["scenes"]] and m["back"] is None


def test_the_whole_script_is_changed_as_asked_and_every_version_kept(app, writes):
    c = app
    m = _movie(c)
    ids = [s["id"] for s in m["scenes"]]
    writes.ask(m, "change", wish="add a dog, and no laughing")
    assert "SCENE 2: The cafe, inside | \nSHOT 3s |  | Close-up of Paula." in writes.told() and "What is asked: add a dog, and no laughing" in writes.told()
    m = writes.answer(m, """PERSON: Rex | dog | small, brown |
SCENE 2 8s: The cafe, inside | Rex runs in.
SHOT 4s | wide shot | Rex runs under the table. | claws
NEW SCENE AFTER 2 5s: The street | Rex runs away.
SHOT 5s | follow | Rex runs down the street.
REMOVE SCENE 3""")
    assert [s["id"] for s in m["scenes"]][:2] == ids[:2] and [s["place"] for s in m["scenes"]] == ["", "The cafe, inside", "The street"] and m["cast"][-1]["name"] == "Rex"
    assert m["back"] == "Before: add a dog, and no laughing"
    writes.ask(m, "change", wish="x")
    now = writes.answer(m, "Sorry, I cannot.")
    assert now["note"].startswith("The language model changed nothing.") and [s["shots"] for s in now["scenes"]] == [s["shots"] for s in m["scenes"]]
    [v] = c.get(f"/api/x/movies/movies/{m['id']}/versions").json()
    assert (v["why"], v["scenes"]) == ("Before: add a dog, and no laughing", 3)
    back = c.post(f"/api/x/movies/movies/{m['id']}/back", json={"version": v["id"]}).json()
    assert [s["place"] for s in back["scenes"]] == ["", "The cafe, inside", ""] and [x["name"] for x in back["cast"]] == ["George", "the cafe", "Paula"]
    assert [x["why"] for x in c.get(f"/api/x/movies/movies/{m['id']}/versions").json()] == ["Before going back", "Before: add a dog, and no laughing"]


def test_a_scene_that_is_back_has_its_video(app, writes):
    from app import db
    c = app
    m = _movie(c)
    con = db.connect()
    con.execute("UPDATE x_movie_scenes SET job = 'j-back', mark = 'm', seed = 7 WHERE id = ?", (m["scenes"][2]["id"],))
    con.commit()
    writes.ask(m, "change", wish="shorter")
    m = writes.answer(m, "REMOVE SCENE 3")
    assert len(m["scenes"]) == 2
    m = c.post(f"/api/x/movies/movies/{m['id']}/back", json={}).json()
    assert m["scenes"][2]["job"] == "j-back"


def test_it_is_looked_over_and_a_story_is_made_up(app, writes):
    c = app
    m = _movie(c)
    writes.ask(m, "review")
    m = writes.answer(m, "SCENE 2 | Nobody reacts. | Show George.\nSCENE 7 | It has no end. | Add one.")
    assert m["review"] == [{"scene": m["scenes"][1]["id"], "wrong": "Nobody reacts.", "fix": "Show George."}, {"scene": None, "wrong": "It has no end.", "fix": "Add one."}]
    writes.ask(m, "idea")
    assert "Surprise me." in writes.told()
    m = writes.answer(m, '<think>hm</think>A dog finds a hat.')
    assert m["story"] == "A dog finds a hat."
    writes.ask(m, "idea")
    assert "Make a better, fuller story" in writes.told()
    m = c.request("DELETE", f"/api/x/movies/movies/{m['id']}/direct").json()
    assert m["asks"] == []


def test_a_story_without_a_language_model_says_which_is_needed(app, monkeypatch):
    from app.extension import writing
    m = _movie(app, story="A story.")
    monkeypatch.setattr(writing, "models", staticmethod(lambda: [{"file": "big.safetensors", "type": "minimax", "here": False}]))
    assert app.post(f"/api/x/movies/movies/{m['id']}/direct", json={}).json()["detail"] == "Writing needs a language model, such as big.safetensors."


LTX, WAN = "local:shelf/Video/ltx25_text_to_video.json", "local:shelf/Video/wan22_text_to_video.json"


def _box(graph: dict) -> dict:
    """What a job's nodes hold, by their class."""
    return {n["class_type"]: n["inputs"] for n in graph.values()}


@pytest.mark.parametrize(("path", "still", "uses"), [(LTX, False, LTX), (LTX, True, LTX.replace("text_to", "image_to")), (PATH, False, PATH.replace("reference", "text")), (PATH, True, PATH.replace("reference", "image"))])
def test_a_scene_is_made_from_words_or_from_its_first_picture(app, path, still, uses):
    from app import db, jobqueue
    c = app
    scene = {"place": "A road", "shots": [{"text": "A dog runs.", "seconds": 4.5, "fixed": True}], **({"still": c.pictures[1]} if still else {})}
    m = _movie(c, path=path, cast=[], scenes=[scene], brief={"shape": "tall"})
    assert m["uses"] == [uses] and m["scenes"][0]["problem"] is None
    r = c.post(f"/api/x/movies/movies/{m['id']}/make", json={})
    assert r.status_code == 200, r.json()
    _queue()
    [job] = [r[0] for r in db.connect().execute("SELECT job FROM x_movie_scenes WHERE movie = ?", (m["id"],))]
    g = jobqueue.graph_of(db.connect(), job)
    said = json.dumps(g)
    assert "A dog runs." in said and ("LoadImage" in _box(g)) == still
    if not still:
        value = lambda x: value(next(v for v in g[x[0]]["inputs"].values() if not isinstance(v, str))) if isinstance(x, list) else x  # noqa: E731
        [size] = [(value(n["inputs"]["width"]), value(n["inputs"]["height"])) for n in g.values() if n["class_type"] in ("EmptyLTXVLatentVideo", "MiniMaxH3ImageToVideo")]
        assert size[0] < size[1], size


def test_a_model_that_makes_one_shot_at_a_time_says_so(app):
    m = _movie(app, path=WAN)
    assert m["scenes"][1]["problem"] == "Scene 2 lasts 6.5 seconds. Wan 2.2 makes 5." and m["scenes"][0]["problem"] is None and m["maker"] == "wan22"
    assert m["scenes"][0]["advice"] == "Wan 2.2 knows George by words only. Say how George looks in the cast."


def test_one_scene_is_made_alone_and_every_earlier_video_stays_in_sight(app, monkeypatch):
    from app import db, events
    c = app
    m = _movie(c, official=True, brief={})
    _make(c, m)
    _queue()
    first = _jobs(c, m)
    _made(c, first)
    events.drain()
    done = _get(c, m)
    videos = [s["video"]["id"] for s in done["scenes"]]
    # what the app says of a scene gets better: that is no change of the movie's
    c.put("/api/texts/movies.said/always", json={"values": {"text": "Something better."}})
    assert [s["stale"] for s in _get(c, m)["scenes"]] == [False] * 3 and "Something better." in _get(c, m)["scenes"][0]["told"]
    c.delete("/api/texts/movies.said/always")
    # every scene needs making again; only the first is asked for
    m = _save(c, done, look="Super 8")
    assert m["to_make"] == 3
    r = _make(c, m, again=[m["scenes"][0]["id"]])
    assert r["queued"]["adding"] + r["queued"]["sent"] == 1 and [(s["stale"], s["old"]) for s in r["movie"]["scenes"]] == [(False, True), (True, False), (True, False)]
    assert [s["video"]["id"] for s in r["movie"]["scenes"]] == videos
    _queue()
    now = _jobs(c, m)
    assert now[0] != first[0] and now[1:] == first[1:]
    assert [s["video"]["id"] for s in _get(c, m)["scenes"]] == videos
    # the script as it was made before is back with the video it had
    [v] = [v for v in c.get(f"/api/x/movies/movies/{m['id']}/versions").json() if v["why"] == "Made"][:1]
    back = c.post(f"/api/x/movies/movies/{m['id']}/back", json={"version": v["id"]}).json()
    assert _jobs(c, m) == first and [s["video"]["id"] for s in back["scenes"]] == videos and not back["scenes"][0]["old"]
    assert db.connect().execute("SELECT state FROM queue WHERE id = ?", (now[0],)).fetchone()[0] == "cancelled"


def test_people_are_cut_out_of_their_pictures_in_the_job(app):
    from app import db, jobqueue
    m = _movie(app, official=True)
    assert m["cuts"]
    _make(app, m)
    _queue()
    con, cut = db.connect(), []
    for job in _jobs(app, m):
        g = jobqueue.graph_of(con, job)
        cut.append([sum(n["class_type"] == t for n in g.values()) for t in ("LoadImage", "RemoveBackground")])
    assert cut == [[1, 1], [3, 2], [1, 1]]  # (the cafe stays whole)
    same = _save(app, m, cast=[{**x, "cut": "no"} for x in m["cast"]])
    assert not same["cuts"] and _states(same) and all(s["stale"] for s in same["scenes"])


def test_who_is_in_a_picture_is_said_before_a_scene_is_made_of_it(app):
    from app import db
    c, con = app, db.connect()
    photo, drawn, redrawn = c.pictures
    con.execute("UPDATE images SET graph_json = NULL WHERE id = ?", (photo,))
    con.execute("UPDATE images SET graph_json = ? WHERE id = ?", (json.dumps({"1": {"class_type": "CLIPTextEncode"}, "2": {"class_type": "KSampler"}}), drawn))
    con.execute("UPDATE images SET graph_json = ? WHERE id = ?", (json.dumps({"1": {"class_type": "LoadImage"}, "2": {"class_type": "KSampler"}}), redrawn))
    con.commit()
    m = _movie(c, known=False)
    assert {x["id"] for x in m["unknown"]} == {photo, redrawn}  # made from words alone: nobody is asked
    make = lambda: c.post(f"/api/x/movies/movies/{m['id']}/make", json={})  # noqa: E731
    assert make().json()["detail"] == "Say who is in the pictures of scene 1 first."
    assert c.post(f"/api/x/movies/movies/{m['id']}/people/{photo}", json={"said": "whatever"}).status_code == 422
    c.post(f"/api/x/movies/movies/{m['id']}/people/{photo}", json={"said": "agreed"})
    m = c.post(f"/api/x/movies/movies/{m['id']}/people/{redrawn}", json={"said": "nobody"}).json()
    assert m["unknown"] == [] and make().status_code == 200
    assert _movie(c, known=False)["unknown"] == []  # asked once for a picture, whatever the movie
    # a scene's first picture too
    con.execute("DELETE FROM x_movie_people")
    con.commit()
    m = _movie(c, known=False, cast=[], scenes=[{"place": "", "still": photo, "shots": [{"text": "He waves."}]}])
    assert m["scenes"][0]["problem"] == "Say who is in the pictures of scene 1 first."


def test_what_there_is_to_choose_from(app):
    got = app.get("/api/x/movies/choices").json()
    assert {"rules", "kinds", "styles", "camera", "makers"} == set(got) and any(k["id"] == "horror" and k["group"] == "Fiction" for k in got["kinds"])
    from app import templates
    for m in got["makers"]:
        for w in m["ways"]:
            for p in (w["refs"], w["words"], w["still"]):
                assert p is None or templates.file(p).is_file(), p


def test_films_of_the_scenes_window_are_movies_and_keep_their_videos(app):
    """A database that had films (app/migrations/0085): each comes over as it was, and nothing of it is made again."""
    from app import db, users
    c = app
    tables = c.movies.__package__
    MIGRATIONS = __import__("sys").modules[f"{tables}.tables"].MIGRATIONS
    from app.migrations import steps
    con = db.connect()
    for table in ("x_movies", "x_movie_scenes", "x_movie_asks", "x_movie_versions", "x_movie_people", "x_movie_asked", "x_movie_defaults", "x_movie_takes"):
        con.execute(f"DROP TABLE {table}")
    steps()[84](con)
    con.execute("INSERT INTO films (id, profile, title, path, pictures, common, settings) VALUES (4, ?, 'Old', ?, ?, 'Night.', '{}')", (users.ROOT_PROFILE, PATH, json.dumps(c.pictures)))
    con.execute("INSERT INTO film_scenes (film, n, prompt, seconds, seed, job) VALUES (4, 1, 'The man in picture 3 waves.', 6.5, 9, 'j1'), (4, 2, 'Picture 1 falls.', 5, 9, NULL)")
    steps()[85](con)
    con.commit()
    for step in MIGRATIONS:
        step(con)
    con.commit()
    m = c.get("/api/x/movies/movies/4").json()
    RULES = c.get("/api/x/movies/choices").json()["rules"]
    assert [s["told"] for s in m["scenes"]] == [f"Night. {RULES} {x} Nobody speaks." + QUIET for x in ("The man in picture 1 waves.", "Picture 1 falls.")]
    assert [(s["seconds"], s["stale"]) for s in m["scenes"]] == [(6.5, False), (5, False)]
    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name LIKE 'film%'").fetchall()


def test_a_movie_from_before_is_told_as_the_others_are_and_its_videos_still_count(app):
    """The step that adds "before": the plain sentences of older movies go, and nothing is made again for it."""
    from app import db
    c = app
    before = __import__("sys").modules[f"{c.movies.__package__}.tables"].before
    m = _movie(c)
    _make(c, m)
    _queue()
    _made(c, _jobs(c, m))
    con = db.connect()
    con.execute("ALTER TABLE x_movie_scenes DROP COLUMN before")
    con.execute("UPDATE x_movie_scenes SET mark = 'old'")
    before(con)
    con.commit()
    now = _get(c, m)
    assert now["official"] and [(s["state"], s["stale"]) for s in now["scenes"]] == [("done", False)] * 3
    [v] = [v for v in c.get(f"/api/x/movies/movies/{m['id']}/versions").json() if v["why"] == "Made"][:1]
    assert json.loads(con.execute("SELECT script FROM x_movie_versions WHERE id = ?", (v["id"],)).fetchone()[0])["scenes"][0]["mark"] is None  # (kept before it was made)


def test_what_the_models_are_told_is_changed_for_all_movies_or_for_one(app):
    c = app
    m, other = _movie(c, official=True), _movie(c, official=True)
    c.put("/api/texts/movies.forms/h3.first", json={"values": {"text": "[Shot 1] {what} Seen as {frame}"}})
    c.put("/api/texts/movies.camera/size.wide", json={"values": {"says": "a very wide shot"}})
    one = m["scenes"][0]
    m = _save(c, m, scenes=[{**one, "shots": [{"text": "George opens the door.", "size": "wide"}]}, *m["scenes"][1:]])
    assert "[Shot 1] <Subject 1> opens the door. Seen as A very wide shot." in m["scenes"][0]["told"]
    # one movie its own: the other is told as before, and only this one's scenes are to be made again
    _make(c, m)
    _queue()
    _made(c, _jobs(c, m))
    brief = {**_get(c, m)["brief"], "texts": {"movies.said/voices.none": {"text": "Silence."}, "movies.writer/how": {"text": "Write well."}}}
    m = _save(c, _get(c, m), brief=brief)
    assert all("Silence." in s["told"] and s["stale"] for s in m["scenes"]) and "Silence." not in _get(c, other)["scenes"][0]["told"]
    # what only the writer is told makes no scene old
    m = _save(c, m, brief={**brief, "texts": {"movies.writer/how": {"text": "Write better."}}})
    assert not any(s["stale"] for s in m["scenes"])
    asking = lambda x: c.post(f"/api/x/movies/movies/{x['id']}/asking", json={"what": "scene", "scene": x["scenes"][0]["id"]}).json()  # noqa: E731
    assert "Write better." in asking(m)["instructions"] and "Write better." not in asking(other)["instructions"]
    # whatever they say, this is added
    assert asking(m)["instructions"].endswith("The movie is for a general audience, with no adult content.")
    assert c.put("/api/texts/movies.gestures/walk", json={"values": {"find": "(walk"}}).status_code == 422


def test_a_type_of_movie_of_ones_own(app):
    c = app
    id = c.post("/api/texts/movies.kinds", json={"label": "Telenovela", "values": {"text": "Everybody has a secret.", "words": "Glossy light."}}).json()["id"]
    assert {"id": id, "label": "Telenovela", "group": "Yours", "words": "Glossy light."} in c.get("/api/x/movies/choices").json()["kinds"]
    m = _movie(c, story="Ana comes in.", brief={"kind": id, "help": "full"})
    said = c.post(f"/api/x/movies/movies/{m['id']}/asking", json={"what": "plan"}).json()
    assert "Type of movie: Telenovela\nEverybody has a secret." in said["instructions"] and said["text"] == "Ana comes in." and m["every"] == "Glossy light."
    c.put("/api/texts/movies.gestures/walk", json={"off": True})
    c.delete(f"/api/texts/movies.kinds/{id}")
    assert _get(c, m)["every"] == ""


def test_a_scene_in_words_of_its_own_with_its_seed_and_another_template(app, monkeypatch):
    from app import templates as every
    c = app
    m = _movie(c)
    one, two, three = m["scenes"]
    m = _save(c, m, scenes=[{**one, "own": "Exactly this.", "seed": 7}, two, three])
    assert m["scenes"][0]["told"] == "Exactly this." and "in your own words" in m["scenes"][0]["advice"] and (m["scenes"][0]["seed"], m["scenes"][1]["seed"]) == (7, two["seed"])
    _make(c, m)
    _queue()
    _made(c, _jobs(c, m))
    m = _save(c, _get(c, m), scenes=[{**x, "shots": [{**x["shots"][0], "text": x["shots"][0]["text"] + " Slowly."}, *x["shots"][1:]]} for x in _get(c, m)["scenes"]])
    assert [s["stale"] for s in m["scenes"]] == [False, True, True]  # its shots say nothing to the model
    assert not _save(c, m, scenes=[{**m["scenes"][0], "own": None}, *m["scenes"][1:]])["scenes"][0]["told"].startswith("Exactly")
    # a template of the user's own, saved from the canvas
    there = c.get("/api/x/movies/templates").json()
    assert PATH in [t["path"] for t in there["refs"]] and all(there[k] for k in there) and not any(t["mine"] for k in there for t in there[k])
    mine = every.save("My H3", c.get("/api/canvas/template", params={"path": PATH, "whole": True}).json())  # as it opens from the movie: with room for every picture
    assert [t["path"] for t in c.get("/api/x/movies/templates").json()["refs"] if t["mine"]] == [mine]
    m = _save(c, _get(c, m), brief={**_get(c, m)["brief"], "templates": {"refs": mine}})
    assert m["uses"] == [mine] and all(s["stale"] for s in m["scenes"]) and not any(s["problem"] for s in m["scenes"]), [s["problem"] for s in m["scenes"]]
    m = _save(c, m, official=True)
    _make(c, m)
    _queue()
    from app import db, jobqueue
    cut = [[sum(n["class_type"] == t for n in jobqueue.graph_of(db.connect(), j).values()) for t in ("LoadImage", "RemoveBackground", "ImageCompositeMasked")] for j in _jobs(c, m)]
    assert cut == [[1, 1, 1], [3, 2, 2], [1, 1, 1]], [s["error"] for s in _get(c, m)["scenes"]]  # people are cut out, the place is not


def _tags(c, id):
    return c.get(f"/api/images/{id}").json()["tags"]


def _parts(c, id):
    return [(a["label"], a["image"]) for a in c.get(f"/api/images/{id}/artifacts").json() if a["kind"] == "part"]


def _finish(c, m):
    from app import events
    c.movies.tick()
    events.drain()
    return _get(c, m)


def _there(c, jobs):
    from app import db
    return [db.connect().execute("SELECT id FROM images WHERE job = ? AND missing = 0", (j,)).fetchone() for j in jobs]


def test_scenes_point_to_their_movie_until_it_is_finished_and_are_a_part_of_it_then(app):
    from app import db
    c = app
    m = _movie(c)
    _make(c, m)
    _queue()
    jobs = _jobs(c, m)
    _made(c, jobs[:1])
    m = _finish(c, m)
    one = m["scenes"][0]["video"]["id"]
    assert _tags(c, one) == ["Movie", "Scene"] and not m["scenes"][0]["video"]["artifact"]
    assert c.get("/api/x/movies/videos").json() == {"of": {str(one): m["id"]}, "open": [one]}
    _made(c, jobs[1:])
    m = _finish(c, m)
    movie = m["video"]["id"]
    # the movie is in the gallery, with its scenes in order; they are not
    assert _tags(c, movie) == ["Movie"] and [x for x, _ in _parts(c, movie)] == ["Scene 1", "Scene 2", "Scene 3"] and _there(c, jobs) == [None] * 3
    assert c.get(m["scenes"][0]["video"]["file"]).status_code == 200 == c.get(m["scenes"][0]["video"]["thumb"]).status_code
    # a scene more, long after: only that one is made, and what was given to the movie goes on to the new one
    c.post("/api/images/rate", json={"ids": [movie], "stars": 4})
    c.put("/api/attributes/tags/values", json={"images": [movie], "value": ["Holidays"]})
    m = _save(c, m, scenes=[*m["scenes"], _scene("", ("George waves.", 5))])
    r = _make(c, m)
    assert m["to_make"] == 1 and r["queued"]["adding"] + r["queued"]["sent"] == 1, (r["queued"], r["movie"]["scenes"][-1])
    _queue()
    assert _jobs(c, m)[:3] == jobs
    _made(c, _jobs(c, m)[3:])
    m = _finish(c, m)
    new = c.get(f"/api/images/{m['video']['id']}").json()
    assert m["video"]["id"] != movie and new["stars"] == 4 and new["tags"] == ["Holidays"] and [x for x, _ in _parts(c, new["id"])] == [f"Scene {k}" for k in (1, 2, 3, 4)]
    assert db.connect().execute("SELECT missing FROM images WHERE id = ?", (movie,)).fetchone()[0] == 2  # the one before: in the trash
    # another take of a scene: the one before is kept with the movie too
    r = _make(c, m, again=[m["scenes"][1]["id"]])
    _queue()
    _made(c, [_jobs(c, r["movie"])[1]])
    m = _finish(c, m)
    assert [x for x, _ in _parts(c, m["video"]["id"])][4:] == ["Scene 2, earlier take"]
    # the movie's video gone for good: its scenes are kept while the movie is, and it is joined again from them
    drop = lambda **o: c.post("/api/images/delete", json={"items": [{"id": m["video"]["id"], "v": m["video"]["file"].split("v=")[1]}], **o})  # noqa: E731
    drop(for_good=True)
    m = _finish(c, m)
    assert m["video"] is None and all(s["state"] == "done" for s in m["scenes"])
    c.post(f"/api/x/movies/movies/{m['id']}/join")
    m = _finish(c, m)
    assert m["video"] and len(_parts(c, m["video"]["id"])) == 5
    # the script deleted with the movie there: nothing changes. Without it, the scenes go back to the gallery
    drop()
    jobs = _jobs(c, m)
    c.delete(f"/api/x/movies/movies/{m['id']}")
    assert all(_there(c, jobs))


def test_scenes_stay_in_the_gallery_and_have_other_tags_when_the_movie_says_so(app):
    c = app
    m = _movie(c, brief={"scenes": "gallery", "movie_tags": ["Film", "Family"], "scene_tags": []})
    _make(c, m)
    _queue()
    jobs = _jobs(c, m)
    _made(c, jobs)
    m = _finish(c, m)
    assert all(_there(c, jobs)) and _tags(c, m["scenes"][0]["video"]["id"]) == [] and _tags(c, m["video"]["id"]) == ["Film", "Family"]
    assert len(_parts(c, m["video"]["id"])) == 3 and c.get("/api/x/movies/videos").json()["open"] == []
    # changed when it is done already: they leave it, and come back
    m = _save(c, m, brief={**m["brief"], "scenes": ""})
    m = _finish(c, m)
    assert _there(c, jobs) == [None] * 3 and len(_parts(c, m["video"]["id"])) == 3
    # one put back by hand stays
    a = next(a for a in c.get(f"/api/images/{m['video']['id']}/artifacts").json() if a["label"] == "Scene 1")
    c.post(f"/api/artifacts/{a['id']}/gallery")
    m = _finish(c, _save(c, _get(c, m), look="Sepia") and _save(c, _get(c, m), look=m["look"]))
    m = _save(c, m, brief={**m["brief"], "scenes": "gallery"})
    m = _finish(c, m)
    assert all(_there(c, jobs)) and not any(s["video"]["artifact"] for s in m["scenes"]) and m["to_make"] == 0


def test_what_new_movies_start_with(app):
    c = app
    d = c.get("/api/x/movies/defaults").json()
    assert not d["own"] and d["official"]
    d = c.put("/api/x/movies/defaults", json={**{k: v for k, v in d.items() if k != "own"}, "look": "It is raining.", "music": True, "longest": 20, "brief": {"pace": "take", "speech": "Spanish"}}).json()
    assert d["own"]
    m = c.post("/api/x/movies/movies", json={}).json()
    assert (m["look"], m["music"], m["longest"], m["brief"]["pace"], m["brief"]["speech"]) == ("It is raining.", True, 20, "take", "Spanish")
    c.delete("/api/x/movies/defaults")
    assert c.post("/api/x/movies/movies", json={}).json()["look"] == ""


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


def test_a_movie_copied_starts_as_the_other_is_written_with_nothing_made(app):
    c = app
    m = _movie(c, story="Paula meets George.")
    _make(c, m)
    _queue()
    _made(c, _jobs(c, m))
    app.movies.tick()
    m = _get(c, m)
    assert m["video"] and _states(m) == ["done"] * 3
    r = c.post(f"/api/x/movies/movies/{m['id']}/copy")
    assert r.status_code == 200, r.json()
    new = r.json()
    same = ("story", "look", "language", "cast", "path", "settings", "music", "keep", "brief", "official", "longest")
    assert new["id"] != m["id"] and new["title"] == "Coffee: a film (copy)" and {k: new[k] for k in same} == {k: m[k] for k in same}
    told = lambda x: [(s["place"], s["about"], s["around"], s["planned"], [(t["text"], t["seconds"]) for t in s["shots"]]) for s in x["scenes"]]  # noqa: E731
    assert told(new) == told(m) and len(new["scenes"]) == 3
    assert new["video"] is None and _states(new) == ["none"] * 3 and new["to_make"] == 3  # nothing made: it is another movie
    assert not {s["id"] for s in new["scenes"]} & {s["id"] for s in m["scenes"]}
    # the two are apart: the copy changed, the other as it was, with its video
    _save(c, new, title="Tea", scenes=new["scenes"][:1])
    assert (_get(c, m)["title"], _states(_get(c, m)), _get(c, m)["video"]["id"]) == ("Coffee: a film", ["done"] * 3, m["video"]["id"])
    assert sorted(x["title"] for x in c.get("/api/x/movies/movies").json()) == ["Coffee: a film", "Tea"]
    assert c.post("/api/x/movies/movies/999999/copy").status_code == 404


def test_a_cloud_model_writes_only_when_it_is_chosen(app, monkeypatch):
    """With no model of this machine installed, writing is refused: a story is never sent to a service nobody chose."""
    from app.extension import Refused, writing
    writer = __import__("sys").modules[app.movies.__name__.replace(".movies.movies", ".movies.writer")]
    ours = {"file": "ours.safetensors", "type": "qwen", "label": "Ours", "here": False}
    cloud = {"file": "cloud:big-one", "type": "server", "label": "big-one, cloud: your text leaves ComfyShelf", "here": True, "cloud": True}
    monkeypatch.setattr(writing, "models", staticmethod(lambda: [ours, cloud]))
    with pytest.raises(Refused):
        writer._model(None)
    with pytest.raises(Refused):
        writer._model("ours.safetensors")  # the one chosen is not installed: not the cloud's in its place
    assert writer._model("cloud:big-one") is cloud
