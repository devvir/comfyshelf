"""What is asked for many files (app/orders): stored and answered at once, made into jobs by a worker."""
from __future__ import annotations

import time

import pytest


@pytest.fixture
def app(monkeypatch, tmp_path):
    """The app over the demo library, an engine that is never handed anything (the queue is paused), and the orders'
    worker run by hand: what a request does, and what is done after it, are told apart."""
    from fastapi.testclient import TestClient

    import app.web as web
    from app import comfy, context, db, orders, prefs
    from app.background import orders as worker
    from tests import test_web as T
    from tests.fake_comfy import FakeComfy
    from tests.samples import make_demo
    # a library of its own, pictures and database: the other tests' stays as they left it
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
    monkeypatch.setattr(worker.worker, "_fn", lambda: None)
    monkeypatch.setattr(orders, "wake", lambda: None)
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan")
        T._wait(c)
        c.put("/api/queue/paused", json={"paused": True})
        c.post("/api/queue/clear")
        ids = [i["id"] for i in c.get("/api/images", params={"limit": 500, "meta": "with", "kind": "images"}).json()["items"]]
        yield c, ids, fc
        c.post("/api/queue/clear")
        c.put("/api/queue/paused", json={"paused": False})
    srv.shutdown()
    db._local.__dict__.clear()
    db.init(shared)  # as the tests after these find it
    prefs.forget()


def _finish():
    from app import db, orders
    n = 0
    while orders.round(db.connect()):
        n += 1
    return n


def _line():
    from app import db
    return [tuple(r) for r in db.connect().execute("""SELECT s.source_id, s.kind FROM queue q JOIN submissions s ON s.prompt_id = q.id
                                                      WHERE q.state = 'waiting' ORDER BY q.position""")]


def _requests(ids):
    return {"/api/gen/submit": {"image_ids": ids, "seed_mode": "random", "count": 1},
            "/api/enhance": {"image_ids": ids, "kind": "textures"},
            "/api/apply": {"path": "local:shelf/Upscale/upscale_2x.json", "image_ids": ids},
            "/api/inspect": {"image_ids": ids, "checkers": [{"id": "counts"}]}}


def _template_for_pictures(c):
    from app.routes import applying
    return next(t["path"] for t in applying.applicable() if t["applies_to"] == "images" and not t.get("together") and not t["keeps_source"])


def test_asking_for_many_files_is_a_put_whatever_is_asked(app, monkeypatch):
    """Every action on many files stores what was asked and answers: no job is worked out in the request, and nothing is
    asked of an engine (here one that fails the test when a request reaches it)."""
    from app import comfy, db, generate, enhance, orders
    from app.inspection import jobs
    from app.routes import applying
    c, ids, _fc = app
    requests = _requests(ids[:10])
    requests["/api/apply"]["path"] = _template_for_pictures(c)

    def never(*_a, **_k):
        raise AssertionError("worked out in the request")
    with monkeypatch.context() as m:
        for where, name in ((generate, "plan_many"), (enhance, "submit"), (jobs, "submit"), (applying, "jobs_of"), (comfy.Client, "_req")):
            m.setattr(where, name, never)
        for path, body in requests.items():
            began = time.perf_counter()
            r = c.post(path, json=body)
            took = time.perf_counter() - began
            assert r.status_code == 200, (path, r.json())
            assert (r.json()["adding"], r.json()["sent"], r.json()["prompt_ids"]) == (10, 0, []), (path, r.json())
            assert took < 1.0, (path, took)
    assert _line() == [] and orders.left(db.connect()) == 10 * len(requests)
    every = {m_.name for m_ in __import__("pkgutil").iter_modules(orders.__path__)}
    assert {r[0] for r in db.connect().execute("SELECT kind FROM orders")} == every - {"scene"}  # every kind there is (a film's scenes: test_films.py)
    assert c.get("/api/comfy/status").json()["adding"] == 10 * len(requests)
    assert c.post("/api/queue/adding/stop").json() == {"stopped": 10 * len(requests)}
    assert _finish() == 0 and _line() == []


def test_the_jobs_come_in_order_a_few_at_a_time_and_at_the_top_when_asked(app):
    from app import db, orders
    c, ids, _fc = app
    few, more, last = ids[:6], ids[6:16], ids[16:18]
    assert c.post("/api/gen/submit", json={"image_ids": few, "seed_mode": "random", "count": 1}).json()["adding"] == 6
    assert orders.round(db.connect())
    assert 0 < len(_line()) < 6  # the first jobs are in the queue while the rest are still to come
    _finish()
    assert [s for s, _ in _line()] == few
    c.post("/api/gen/submit", json={"image_ids": more, "seed_mode": "random", "count": 2, "front": True})
    c.post("/api/gen/submit", json={"image_ids": last, "seed_mode": "random", "count": 1, "front": True})  # asked after it: above it
    _finish()
    assert [s for s, _ in _line()] == last + [i for i in more for _ in range(2)] + few


def test_an_order_goes_on_after_a_restart_and_says_what_it_left_out(app):
    from app import db, events, orders
    c, ids, _fc = app
    said = []

    def heard(e):
        said.append(e.data)
    events.on("order.done")(heard)
    try:
        c.post("/api/gen/submit", json={"image_ids": [*ids[:8], 999_999], "seed_mode": "list", "seed_spec": "41"})
        orders.round(db.connect())
        orders._size.clear()  # what the process knew is gone; what was asked is in the database
        _finish()
        events.drain()
    finally:
        events._listeners["order.done"].remove(heard)
    assert len(said) == 1 and said[0]["sent"] == len(_line()) >= 3 and said[0]["failed"] == 1, said  # (two that would make the same job count once)
    assert said[0]["reasons"] == ["This file has no ComfyUI workflow."] and orders.left(db.connect()) == 0
    c.post("/api/gen/submit", json={"image_ids": ids[:8], "seed_mode": "list", "seed_spec": "41"})
    n = len(_line())
    _finish()
    assert len(_line()) == n  # asked again: every one is queued already


def test_what_is_wrong_with_the_request_ends_it_and_an_engine_away_does_not(app, monkeypatch):
    from app import comfy, db, orders
    from app.choosing import GenError
    from app.orders import new_task
    c, ids, _fc = app
    real = new_task.work

    def away(*_a):
        raise comfy.ComfyError("away")
    c.post("/api/gen/submit", json={"image_ids": ids[:5], "seed_mode": "random", "count": 1})
    monkeypatch.setattr(new_task, "work", away)
    assert not orders.round(db.connect()) and orders.left(db.connect()) == 5  # kept, for the next round
    monkeypatch.setattr(new_task, "work", real)
    _finish()
    assert len(_line()) == 5

    def wrong(*_a):
        raise GenError("ComfyUI is missing something.")
    monkeypatch.setattr(new_task, "work", wrong)
    c.post("/api/gen/submit", json={"image_ids": ids[:5], "seed_mode": "random", "count": 1})
    _finish()
    assert orders.left(db.connect()) == 0 and len(_line()) == 5

    calls = []

    def broken(c_, sources, request):
        calls.append(len(sources))
        raise RuntimeError("a bug")
    monkeypatch.setattr(new_task, "work", broken)  # never tried again and again: its files are left out, one part after another
    c.post("/api/gen/submit", json={"image_ids": ids[:9], "seed_mode": "random", "count": 1})
    _finish()
    assert sum(calls) == 9 and orders.left(db.connect()) == 0


def test_one_picture_with_very_many_seeds_is_stored_too(app):
    c, ids, _fc = app
    r = c.post("/api/gen/submit", json={"image_id": ids[0], "seed_mode": "random", "count": 3000}).json()
    assert (r["adding"], r["sent"]) == (1, 0)
    _finish()
    assert len(_line()) == 3000
    assert c.post("/api/gen/submit", json={"image_id": ids[0], "seed_mode": "random", "count": 20}).json()["sent"] == 20


def test_clearing_the_queue_stops_what_is_being_added_even_a_part_under_way(app, monkeypatch):
    from app import db, orders
    from app.orders import new_task
    c, ids, _fc = app
    real = new_task.work

    def cleared_meanwhile(c_, sources, request):
        out = real(c_, sources, request)
        assert _line()
        c.post("/api/queue/adding/stop")
        return out
    monkeypatch.setattr(new_task, "work", cleared_meanwhile)
    c.post("/api/gen/submit", json={"image_ids": ids[:8], "seed_mode": "random", "count": 1})
    orders.round(db.connect())
    assert _line() == [] and orders.left(db.connect()) == 0


def test_only_one_place_queues_the_jobs_of_library_files():
    """One owner for how such a job is queued (app/sending.py): anything else that writes a submission is another way
    of doing it, which a fix to the one would miss."""
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / "app"
    assert [p.name for p in root.rglob("*.py") if "INSERT INTO submissions" in p.read_text() and p.parent.name != "migrations"] == ["sending.py"]


def test_an_order_of_a_kind_there_is_no_more_does_not_stop_those_after_it(app):
    from app import db, orders
    c, ids, _fc = app
    con = db.connect()
    con.execute("INSERT INTO orders (kind, profile, sources, request, total, created_at) VALUES ('gone', 1, '[1, 2]', '{}', 2, 0)")
    con.commit()
    had = len(_line())
    c.post("/api/gen/submit", json={"image_ids": ids[:6], "seed_mode": "list", "seed_spec": "77"})
    _finish()
    assert orders.left(con) == 0 and len(_line()) > had
