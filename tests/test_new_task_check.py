"""New task's check (what Queue would do) and Queue itself, on a library of a few hundred images: the work they do
does not grow with the selection beyond each image's own share, nothing in them waits on a busy engine, an image
in the trash is not made again, and Queue pressed while the check is under way takes the check's jobs."""
import os
import threading
import time

import pytest

from app import comfy, db, generate, scanner
from app import shelf as shelf_mod
from app.shelf import Shelf
from app.states import IMG
from tests.fake_comfy import FakeComfy
from tests.samples import graph, write_png

IMAGES = 120


@pytest.fixture(scope="module")
def lib(tmp_path_factory):
    """IMAGES images (two models, sweeps of CFG, a prompt each), scanned, a stand-in engine, and a shelf of workflows."""
    tmp = tmp_path_factory.mktemp("check")
    root = tmp / "images"
    for i in range(IMAGES):
        write_png(root / f"ComfyUI_{i:05d}_.png", graph(ckpt=("juggernautXL_ragnarok.safetensors", "cyberrealisticXL_v60.safetensors")[i % 2],
                                                         cfg=(1.0, 1.5, 2.0)[i % 3], seed=5000 + i, scene=f"in a cafe, take {i}"), (40 + i, 90, 120), str(i))
    old = time.time() - 3600
    for p in root.rglob("*.png"):
        os.utime(p, (old, old))
    from app import context  # noqa: F401 - it opens the app's own database when first imported: before this one
    db._local.__dict__.clear()
    db.init(tmp / "t.sqlite")
    scanner.scan([root], [], log=lambda *_: None)
    engine = FakeComfy(root / "output")
    engine.paused = True
    srv = engine.serve()
    client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    client.options(), shelf_mod.model_files(client)  # what the window's template asks first: the engine's lists
    ids = [r[0] for r in db.connect().execute(f"SELECT id FROM images WHERE missing = {IMG.PRESENT} ORDER BY id")]
    assert len(ids) == IMAGES
    yield client, Shelf(tmp / "shelf"), ids
    srv.shutdown()


def _req(ids, **kw):
    return {"image_ids": ids, "seed_mode": "list", "seed_spec": "1-3", **kw}


def _counted(fn):
    """fn() with the SQL statements it ran and the times it read the shelf's workflows or the engine's model lists."""
    c, n = db.connect(), {"sql": 0, "shelf": 0, "lists": 0}
    c.set_trace_callback(lambda _: n.__setitem__("sql", n["sql"] + 1))
    real_flows, real_files = Shelf.workflows, shelf_mod.model_files

    def flows(*a, **k):
        n["shelf"] += 1
        return real_flows(*a, **k)

    def files(*a, **k):
        n["lists"] += 1
        return real_files(*a, **k)
    Shelf.workflows, shelf_mod.model_files = flows, files
    try:
        out = fn(c)
    finally:
        c.set_trace_callback(None)
        Shelf.workflows, shelf_mod.model_files = real_flows, real_files
    return out, n


def test_the_check_does_the_same_lookups_for_10_images_or_100(lib):
    """Each image costs its own share of work: the library, the queue, the shelf and the engine's lists are read the
    same number of times however many images are selected."""
    client, shelf, ids = lib
    plan = lambda n: lambda c: generate.plan_many(c, _req(ids[:n]), client.known(generate.LISTS), shelf)  # noqa: E731
    plan(10)(db.connect())  # once before, as the window does: the shelf's recipes are written the first time
    few, n_few = _counted(plan(10))
    many, n_many = _counted(plan(100))
    assert (few["send"], many["send"]) == (30, 300)
    assert n_many == n_few, (n_few, n_many)
    assert n_many["shelf"] <= 2 and n_many["lists"] <= 2


def test_the_check_answers_well_under_a_second(lib):
    client, shelf, ids = lib
    took = []
    for _ in range(4):  # the first reads what the others find read; the best of them is what the work itself takes
        began = time.thread_time()  # its own work: not what else the machine is doing
        p = generate.plan_many(db.connect(), _req(ids[:100]), client.known(generate.LISTS), shelf)
        took.append(time.thread_time() - began)
    assert p["send"] == 300 and min(took) < 0.5, took  # about 0.1 s on a laptop (it was 0.8 s here, and much more with a real engine)


def test_the_check_and_queue_never_wait_on_a_busy_engine(lib, monkeypatch):
    """An engine busy generating can take seconds to answer. The check and Queue use what it said before; what it
    never said (a node's definition) is asked for behind the scenes, not by the request."""
    client, shelf, ids = lib
    client._cache = {k: v for k, v in client._cache.items() if k.startswith("/object_info/") and k[13:] in generate.LISTS}  # the lists only
    real, asked = client._req, []

    def busy(method, path, body=None, timeout=None):
        asked.append((threading.current_thread().name, path))
        time.sleep(1)
        return real(method, path, body, timeout)
    monkeypatch.setattr(client, "_req", busy)
    c = db.connect()
    began = time.perf_counter()
    worked = generate.work_out(c, _req(ids[:50], seed_spec="91-92"), None, client.known(generate.LISTS), shelf)
    sent = generate.queue(c, generate.work_out(c, _req(ids[:50], seed_spec="91-92"), None, client.known(generate.LISTS), shelf), {})
    took = time.perf_counter() - began
    assert worked["send"] == 100 and sent["sent"] == 100
    assert took < 1, took
    assert asked and all(t == "comfy-refresh" for t, _ in asked), asked  # the nodes' definitions, asked behind the scenes


def test_an_image_in_the_trash_is_not_made_again(lib):
    client, shelf, ids = lib
    c, iid = db.connect(), ids[7]
    same = {"image_ids": [iid], "seed_mode": "same"}
    assert generate.plan_many(c, same, client.known(generate.LISTS), shelf)["exist"] == 1
    c.execute("UPDATE images SET missing = ? WHERE id = ?", (int(IMG.TRASHED), iid))
    c.commit()
    try:
        p = generate.plan_many(c, same, client.known(generate.LISTS), shelf)
        assert (p["send"], p["exist"], p["trashed"]) == (0, 0, 1)
        assert generate.submit_many(c, same, client.known(generate.LISTS), shelf)["skipped_trashed"] == 1
    finally:
        c.execute("UPDATE images SET missing = ? WHERE id = ?", (int(IMG.PRESENT), iid))
        c.commit()


def test_queue_pressed_during_the_check_takes_the_checks_jobs(lib, monkeypatch):
    """The jobs are worked out once: Queue waits for the check under way and queues what it found."""
    client, shelf, ids = lib
    real, calls, gate = generate.plan_many, [], threading.Event()

    def slow(*a, **k):
        calls.append(1)
        gate.wait(5)
        return real(*a, **k)
    monkeypatch.setattr(generate, "plan_many", slow)
    req, out = _req(ids[:20], seed_mode="random", count=2), {}
    work = lambda r: generate.work_out(db.connect(), r, None, client.known(generate.LISTS), shelf)  # noqa: E731
    check = threading.Thread(target=lambda: out.setdefault("check", work(req)))
    check.start()
    while not calls:
        time.sleep(0.01)
    press = threading.Thread(target=lambda: out.setdefault("sent", generate.queue(db.connect(), work({**req, "front": True}), {"front": True})))
    press.start()
    time.sleep(0.2)
    gate.set()
    check.join(10), press.join(10)
    assert len(calls) == 1
    seeds = sorted(j["seed"] for _, p in out["check"]["plans"] for j in p["send"])
    queued = [r[0] for r in db.connect().execute(f"SELECT seed FROM submissions WHERE prompt_id IN ({','.join('?' * len(out['sent']['prompt_ids']))})",
                                                 out["sent"]["prompt_ids"])]
    assert out["sent"]["sent"] == 40 and sorted(queued) == seeds  # the random seeds the check showed, and no others
