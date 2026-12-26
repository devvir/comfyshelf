"""Films (app/films.py): a script of several scenes, each made by a job of its own, joined once all are there."""
from __future__ import annotations

import json
import time

import pytest

PATH = "local:shelf/Video/h3_reference_to_video.json"


@pytest.fixture
def app(monkeypatch, tmp_path):
    """The app over a library of its own, with the workers this is about run by hand and the queue paused."""
    from fastapi.testclient import TestClient

    import app.web as web
    from app import comfy, context, db, films, orders, prefs
    from app.background import films as film_worker, orders as order_worker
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
    for worker, module in ((order_worker, orders), (film_worker, films)):
        monkeypatch.setattr(worker.worker, "_fn", lambda: None)
        monkeypatch.setattr(module, "wake", lambda: None)
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan")
        T._wait(c)
        c.put("/api/queue/paused", json={"paused": True})
        c.pictures = [i["id"] for i in c.get("/api/images", params={"limit": 500, "kind": "images"}).json()["items"]][:3]
        c.folder = tmp_path / "images"
        yield c
        c.post("/api/queue/clear")
    srv.shutdown()
    db._local.__dict__.clear()
    db.init(shared)
    prefs.forget()


def _script(c, **over):
    return {"title": "Coffee: a film", "path": PATH, "pictures": c.pictures, "common": "A small cafe at dusk.", "scenes": [
        {"prompt": "Wide shot. The man in picture 1 opens the door.", "seconds": 5},
        {"prompt": "Close-up of the woman in picture 3. She looks up.", "seconds": 6.5},
        {"prompt": "The man in picture 1 sits down with the woman in <Picture 3>.", "seconds": 5}], **over}


def _queue():
    from app import db, orders
    while orders.round(db.connect()):
        pass


def _jobs(fid):
    from app import db, films
    return [s["job"] for s in films.scenes(db.connect(), fid)]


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


def test_each_scene_is_a_job_made_from_the_pictures_it_names(app):
    from app import db, jobqueue
    c = app
    r = c.post("/api/films", json=_script(c))
    assert r.status_code == 200, r.json()
    film = r.json()["film"]
    assert r.json()["queued"]["adding"] == 3 and [s["state"] for s in film["scenes"]] == ["adding"] * 3
    _queue()
    film = c.get(f"/api/films/{film['id']}").json()
    assert [s["state"] for s in film["scenes"]] == ["waiting"] * 3
    con, told = db.connect(), []
    for job in _jobs(film["id"]):
        g = jobqueue.graph_of(con, job)
        row = con.execute("SELECT task, inputs FROM queue WHERE id = ?", (job,)).fetchone()
        text = next(n["inputs"]["value"] for n in g.values() if n["class_type"] == "PrimitiveStringMultiline")
        seconds = next(n["inputs"]["value"] for n in g.values() if n["class_type"] == "PrimitiveFloat")
        told.append((row["task"], sum(n["class_type"] == "LoadImage" for n in g.values()), len(json.loads(row["inputs"])), text, seconds))
    quiet = " No background music."
    assert told == [
        ("Scene 1 · Coffee: a film", 1, 1, "A small cafe at dusk. Wide shot. The man in <Picture 1> opens the door." + quiet, 5),
        ("Scene 2 · Coffee: a film", 1, 1, "A small cafe at dusk. Close-up of the woman in <Picture 1>. She looks up." + quiet, 6.5),  # its only picture: the first of its job
        ("Scene 3 · Coffee: a film", 2, 2, "A small cafe at dusk. The man in <Picture 1> sits down with the woman in <Picture 2>." + quiet, 5)]
    shas = [con.execute("SELECT sha256 FROM images WHERE id = ?", (i,)).fetchone()[0][:16] for i in c.pictures]  # (by content: a scan may be filing them elsewhere)
    inputs = [json.loads(con.execute("SELECT inputs FROM queue WHERE id = ?", (j,)).fetchone()[0]) for j in _jobs(film["id"])]
    assert [[name.removeprefix("shelf-").split(".")[0] for _, name in x] for x in inputs] == [[shas[0]], [shas[2]], [shas[0], shas[2]]]
    assert len({s["seed"] for s in film["scenes"]}) == 3


def test_the_film_is_joined_once_every_scene_is_there_and_only_what_changed_is_made_again(app):
    from app import db, events, films, media
    c = app
    fid = c.post("/api/films", json=_script(c)).json()["film"]["id"]
    _queue()
    first = _jobs(fid)
    _made(c, first[:2])
    films.tick()
    film = c.get(f"/api/films/{fid}").json()
    assert film["video"] is None and [s["state"] for s in film["scenes"]] == ["done", "done", "waiting"]
    _made(c, first[2:])
    assert c.get(f"/api/films/{fid}").json()["joining"]
    films.tick()
    film = c.get(f"/api/films/{fid}").json()
    assert (film["error"], film["joining"], [s["state"] for s in film["scenes"]]) == (None, False, ["done"] * 3)
    assert film["video"]
    made = c.get(f"/api/images/{film['video']['id']}").json()
    path = made["full_path"]
    assert path.endswith("Coffee a film.mp4") and media.timing(path)[1] == 6 + 7 + 6  # (the last one made alone: six frames)
    assert "[Scene 1] Wide shot." in made["positive"] and "[Scene 3]" in made["positive"]  # described by the whole script
    # its menu, and each scene's, opens the script
    cards = {i["id"]: i["film"] for i in c.get("/api/images", params={"kind": "videos", "limit": 100}).json()["items"]}
    assert cards[film["video"]["id"]] == fid and all(cards[s["video"]["id"]] == fid for s in film["scenes"])
    assert c.get("/api/films").json()[0] | {"changed_at": 0, "thumb": ""} == {"id": fid, "title": "Coffee: a film", "scenes": 3, "done": 3, "failed": 0, "changed_at": 0, "thumb": "", "video": film["video"]["id"]}
    films.tick()
    assert c.get(f"/api/films/{fid}").json()["video"]["id"] == film["video"]["id"]  # nothing new: not joined again
    # the second scene changed, the third taken out, a new one put first: one kept, two made; the film before to the trash
    s = film["scenes"]
    keep = lambda x: {k: x[k] for k in ("id", "prompt", "seconds", "seed")}  # noqa: E731
    again = c.post("/api/films", json=_script(c, id=fid, scenes=[{"prompt": "The cafe in picture 2 from the street.", "seconds": 5}, keep(s[0]), {**keep(s[1]), "prompt": "The woman in picture 3 laughs."}])).json()
    assert again["queued"]["adding"] == 2 and [x["state"] for x in again["film"]["scenes"]] == ["adding", "done", "adding"]
    _queue()
    new = _jobs(fid)
    assert new[1] == first[0] and not {new[0], new[2]} & set(first)
    _made(c, [new[0], new[2]])
    films.tick()
    events.drain()
    after = c.get(f"/api/films/{fid}").json()
    assert after["video"]["id"] != film["video"]["id"]
    assert db.connect().execute("SELECT trashed FROM images WHERE id = ?", (film["video"]["id"],)).fetchone()[0]
    # the same script saved again asks for nothing; one scene asked for again is made with another seed
    same = c.post("/api/films", json=_script(c, id=fid, scenes=[keep(x) for x in after["scenes"]])).json()
    assert same["queued"]["adding"] == same["queued"]["sent"] == 0
    one = c.post("/api/films", json=_script(c, id=fid, keep=True, scenes=[keep(x) | {"again": x is after["scenes"][1]} for x in after["scenes"]])).json()
    assert one["queued"]["sent"] == 1 and one["film"]["scenes"][1]["seed"] != after["scenes"][1]["seed"]
    # another order alone: joined again from the same videos
    c.post("/api/queue/clear")
    turned = c.post("/api/films", json=_script(c, id=fid, keep=True, scenes=[keep(after["scenes"][2]), keep(after["scenes"][0])])).json()
    assert turned["queued"]["sent"] == 0 and turned["film"]["joining"]
    films.tick()
    last = c.get(f"/api/films/{fid}").json()
    assert last["video"]["id"] != after["video"]["id"]
    assert not db.connect().execute("SELECT trashed FROM images WHERE id = ?", (after["video"]["id"],)).fetchone()[0]  # kept, as asked
    # the script deleted: its videos stay
    assert c.delete(f"/api/films/{fid}").json()["ok"] and c.get(f"/api/films/{fid}").status_code == 404
    assert c.get(f"/api/images/{last['video']['id']}").json()["film"] is None


def test_a_changed_scene_takes_its_job_out_of_the_queue_and_a_cancelled_or_failed_one_is_made_again(app):
    from app import db
    c = app
    film = c.post("/api/films", json=_script(c)).json()["film"]
    fid = film["id"]
    _queue()
    a, b, d = _jobs(fid)
    con = db.connect()
    con.execute("UPDATE queue SET state = 'failed', error = 'Out of memory' WHERE id = ?", (b,))
    con.commit()
    now = c.get(f"/api/films/{fid}").json()
    assert (now["scenes"][1]["state"], now["scenes"][1]["error"]) == ("failed", "Out of memory")
    c.post("/api/queue/cancel", json={"ids": [d]})
    assert c.get(f"/api/films/{fid}").json()["scenes"][2]["state"] == "none"
    sc = [{k: s[k] for k in ("id", "prompt", "seconds", "seed")} for s in now["scenes"]]
    sc[0]["prompt"] = "The man in picture 1 closes the door."
    r = c.post("/api/films", json=_script(c, id=fid, scenes=sc)).json()
    assert r["queued"]["adding"] == 3
    assert con.execute("SELECT state FROM queue WHERE id = ?", (a,)).fetchone()[0] == "cancelled"
    _queue()
    assert len(set(_jobs(fid)) | {a, b, d}) == 6


def test_what_is_wrong_with_a_script_is_said_before_anything_is_stored(app):
    from app import db
    c = app
    say = lambda **over: c.post("/api/films", json=_script(c, **over)).json()["detail"]  # noqa: E731
    one = {"prompt": "A door.", "seconds": 5}
    assert say(scenes=[one]) == "Write at least two scenes."
    assert say(scenes=[one, {"prompt": " ", "seconds": 5}]) == "Scene 2 is empty."
    assert say(scenes=[one, {"prompt": "The dog in picture 7.", "seconds": 5}]) == "Scene 2 names picture 7, and the film has 3 pictures."
    assert say(path="local:shelf/Video/h3_first_last_frame.json") == "This template does not make scenes."
    assert say(pictures=[*c.pictures, 999_999]) == "One of the pictures is no longer in the gallery."
    assert say(id=12345) == "That film no longer exists."
    assert db.connect().execute("SELECT COUNT(*) FROM films").fetchone()[0] == 0
    assert c.post("/api/films", json=_script(c, pictures=c.pictures[:1], scenes=[one, one])).status_code == 200  # one picture is enough


def test_every_template_that_makes_scenes_does_with_any_number_of_pictures():
    """Its spec says scenes: it is built for one picture to the most it takes, with the settings a scene gives it."""
    from app import templates
    from app.routes import applying
    from tests.test_templates import DEFS
    paths = [t["path"] for g in templates.index() for t in g["templates"] if t.get("scenes")]
    assert len(paths) >= 2 and PATH in paths
    for path in paths:
        wf, kind = applying._template(path)
        both = applying._together(wf)
        assert kind == "images" and both["tag"], path
        for n in (1, both["max"]):
            from tools import templates as builder
            made = builder.build(wf["extra"]["shelf"]["spec"], DEFS, pictures=n)[1]
            assert sum(x["type"] == "LoadImage" for x in made["nodes"]) == n, (path, n)
            names = {s["name"] for s in applying._settings(made, DEFS)}
            assert {"Prompt", "Seconds"} <= names, (path, names)


def test_a_story_is_split_into_scenes_that_name_the_pictures():
    from app import prompting
    said = prompting.scenes_style(4, 3).instructions
    assert "Exactly 4 scenes" in said and "3 pictures" in said and '"#4"' in said and "{" not in said
    assert "picture 1" not in prompting.scenes_style(2, 0).instructions
