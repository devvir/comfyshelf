"""The Queue tab: ComfyUI's queue in order, moving jobs (same id, same client), cancelling, estimates."""
import time

import pytest

from app import comfy, db, families, queue
from app.anatomy import Anatomy
from tests.fake_comfy import FakeComfy


def graph(seed, model="SDXL/juggernautXL.safetensors", steps=20, size=1024):
    g = families.recipe("sdxl", "txt2img")
    a = Anatomy(g)
    a.set(g, "model", model)
    a.set(g, "seed", seed)
    a.set(g, "steps", steps)
    a.set_size(g, size, size)
    return g


@pytest.fixture
def env(tmp_path):
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    queue._info.clear(); queue._hist.update(at=0.0, key=None, items=[])
    fc = FakeComfy(tmp_path / "out", run_seconds=0.05)
    fc.paused = True
    srv = fc.serve()
    client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    other = comfy.Client(client.url)  # ComfyUI's own page, say
    yield db.connect(), fc, client, other
    srv.shutdown()


def wait_done(fc, n, timeout=10):
    t0 = time.time()
    while len(fc.history) < n or fc.running:
        assert time.time() - t0 < timeout, "jobs didn't finish"
        time.sleep(0.05)


def order(c, client):
    return [j["seed"] for j in queue.snapshot(c, client, limit=500)["pending"]]


def test_pending_jobs_in_order_with_settings(env):
    c, fc, client, other = env
    for s in (1, 2, 3):
        other.queue_prompt(graph(s))
    client.queue_prompt(graph(9), front=True)
    snap = queue.snapshot(c, client)
    assert [j["seed"] for j in snap["pending"]] == [9, 1, 2, 3]  # by number, not as ComfyUI lists them
    j = snap["pending"][0]
    assert (j["source"], snap["pending"][1]["source"]) == ("ComfyShelf", "ComfyUI")
    assert (j["model"], j["steps"], j["size"], j["family"]) == ("juggernautXL", 20, "1024×1024", "sdxl")


def test_moving_keeps_the_job(env):
    c, fc, client, other = env
    ids = [other.queue_prompt(graph(s)) for s in (1, 2, 3, 4, 5)]
    queue.move(client, [ids[3], ids[4]], "top")
    assert order(c, client) == [4, 5, 1, 2, 3]
    queue.move(client, [ids[0]], "bottom")
    assert order(c, client) == [4, 5, 2, 3, 1]
    queue.move(client, [ids[0], ids[2]], "before", ids[4])  # one block, in the order given
    assert order(c, client) == [4, 1, 3, 5, 2]
    queue.move(client, [ids[3]], "after", ids[1])
    assert order(c, client) == [1, 3, 5, 2, 4]
    pend = {p[1]: p for p in fc.pending}
    assert set(pend) == set(ids) and all(p[3]["client_id"] == other.client_id for p in pend.values())  # same ids, progress still to whoever queued them
    fc.paused = False
    wait_done(fc, 5)
    time.sleep(0.2)
    assert set(fc.history) == set(ids) and len(fc.received) == 5 + 6  # each ran once (5 sent, 6 put back by the moves)


def test_a_job_that_started_is_left_alone(env):
    c, fc, client, other = env
    a, b = other.queue_prompt(graph(1)), other.queue_prompt(graph(2))
    fc.running, fc.pending[:] = (a, graph(1)), [x for x in fc.pending if x[1] != a]  # a starts before the move
    r = queue.move(client, [a, b], "top")
    assert r["skipped"] == 1 and [p[1] for p in fc.pending] == [b]


def test_cancel_pending_and_running(env):
    c, fc, client, other = env
    a, b, d = (other.queue_prompt(graph(s)) for s in (1, 2, 3))
    queue.cancel(client, [b, d])
    assert [p[1] for p in fc.pending] == [a]


def test_estimates_from_finished_jobs(env):
    c, fc, client, other = env
    fc.paused = False
    for s in (1, 2):
        other.queue_prompt(graph(s, steps=20))
    wait_done(fc, 2)
    fc.paused = True
    other.queue_prompt(graph(3, steps=20))
    other.queue_prompt(graph(4, steps=40))
    other.queue_prompt(graph(5, model="SDXL/other.safetensors", steps=20, size=512))
    snap = queue.snapshot(c, client)
    e = [j["estimate"] for j in snap["pending"]]
    assert e[0] and abs(e[1] / e[0] - 2) < 0.01  # same model, twice the steps
    assert e[2] and abs(e[2] / e[0] - 0.25) < 0.01  # another model: everyone's rate, a quarter of the pixels
    assert snap["pending"][1]["starts"] == pytest.approx(snap["pending"][0]["starts"] + e[0])
    assert snap["done_at"] == pytest.approx(snap["pending"][0]["starts"] + sum(e))
    assert [f["status"] for f in snap["finished"]] == ["done", "done"] and snap["finished"][0]["seconds"] > 0


def test_duplicates(env):
    c, fc, client, other = env
    a = other.queue_prompt(graph(1))
    b = other.queue_prompt(graph(2))
    g = graph(1)
    g["1"] = dict(g["1"]); g["1"]["_meta"] = {"title": "renamed"}  # cosmetic: still the same job
    d = other.queue_prompt(g)
    c.execute("INSERT INTO images (path, sha256, size, mtime_ns, gen_sig) VALUES ('x.png', 'h', 1, 1, ?)", (queue.workflow.signature(graph(2)),))
    jobs = {j["id"]: j for j in queue.snapshot(c, client)["pending"]}
    assert (jobs[a]["dup_of"], jobs[d]["dup_of"], jobs[b]["dup_of"]) == (None, a, None)
    assert jobs[b]["made"] and not jobs[a]["made"]


def test_pages_filter_groups_and_steps(env):
    c, fc, client, other = env
    ids = [other.queue_prompt(graph(s, model=f"SDXL/{'alpha' if s % 2 else 'bravo'}.safetensors")) for s in range(1, 8)]
    snap = queue.snapshot(c, client, limit=3)
    assert ([j["seed"] for j in snap["pending"]], snap["total"], snap["shown"], len(snap["ids"])) == ([1, 2, 3], 7, 7, 7)
    assert [j["seed"] for j in queue.snapshot(c, client, offset=6, limit=3)["pending"]] == [7]
    f = queue.snapshot(c, client, q="ALPHA")
    assert [j["seed"] for j in f["pending"]] == [1, 3, 5, 7] and f["shown"] == 4 and f["total"] == 7
    assert [j["pos"] for j in f["pending"]] == [1, 3, 5, 7]  # places in the queue, filtered or not
    assert [j["pos"] for j in queue.snapshot(c, client, offset=6, limit=3)["pending"]] == [7]
    assert [j["pos"] for j in queue.snapshot(c, client, sort="seed", desc=True, limit=2)["pending"]] == [7, 6]
    g = queue.snapshot(c, client, group="model")
    assert [j["seed"] for j in g["pending"]] == [1, 3, 5, 7, 2, 4, 6] and [(x["key"], x["count"]) for x in g["groups"]] == [("alpha", 4), ("bravo", 3)]
    queue.move(client, [ids[2], ids[3]], "up")  # past the nearest job that isn't moving
    assert order(c, client) == [1, 3, 4, 2, 5, 6, 7]
    queue.move(client, [ids[0]], "down")
    assert order(c, client) == [3, 1, 4, 2, 5, 6, 7]
    assert queue.move(client, [ids[6]], "down") == {"moved": 0, "skipped": 0}


def test_with_the_queue_manager_extension(env):
    c, fc, client, other = env
    fc.manager = True  # ComfyUI's /queue lists no pending job; the extension has them all
    ids = [other.queue_prompt(graph(s)) for s in range(1, 451)]
    assert client.queue()[1] == set(ids)  # New task's "already queued" check sees them too
    snap = queue.snapshot(c, client, limit=100)
    assert (snap["total"], len(snap["pending"]), snap["pending"][0]["seed"], snap["manager"], snap["paused"]) == (450, 100, 1, True, True)
    queue.move(client, ids[200:420], "top")  # 220 jobs: two calls of up to 200, order kept
    assert order(c, client)[:3] == [201, 202, 203] and order(c, client)[218:222] == [419, 420, 1, 2]
    queue.move(client, [ids[0]], "down")
    assert order(c, client)[220:223] == [2, 1, 3]
    queue.cancel(client, ids[:300])
    assert queue.snapshot(c, client)["total"] == 150


def test_sorting_the_list_not_the_queue(env):
    c, fc, client, other = env
    for s, steps in ((5, 30), (2, 20), (9, 25)):
        other.queue_prompt(graph(s, steps=steps))
    assert [j["seed"] for j in queue.snapshot(c, client, sort="seed")["pending"]] == [2, 5, 9]
    assert [j["seed"] for j in queue.snapshot(c, client, sort="settings", desc=True)["pending"]] == [5, 9, 2]
    assert order(c, client) == [5, 2, 9]  # the queue itself is as it was



@pytest.mark.parametrize("manager", [False, True])
def test_moving_a_sorted_selection(env, manager):
    """Selected in a sorted list and moved: one block, in the order seen; up/down go by the head."""
    c, fc, client, other = env
    fc.manager = manager
    q = {s: other.queue_prompt(graph(s)) for s in (3, 4, 1, 2, 5)}
    queue.move(client, [q[2], q[3]], "top")  # sorted by seed: 2 above 3
    assert order(c, client) == [2, 3, 4, 1, 5]
    queue.move(client, [q[1], q[3]], "down")  # 1 is furthest down: past 5, with 3 right behind it in the order seen
    assert order(c, client) == [2, 4, 5, 1, 3]
    queue.move(client, [q[5], q[2]], "up")  # 2 is at the top: the block gathers there, as seen
    assert order(c, client) == [5, 2, 4, 1, 3]
    assert queue.move(client, [q[5], q[2]], "up") == {"moved": 0, "skipped": 0}  # already there


def test_names_given_later_show_at_once(env):
    c, fc, client, other = env
    fc.paused = False
    other.queue_prompt(graph(1))
    wait_done(fc, 1)
    fc.paused = True
    other.queue_prompt(graph(2))
    snap = queue.snapshot(c, client)
    job, done = snap["pending"][0], snap["finished"][0]
    assert job["prompt_alias"] is None and job["model"] == "juggernautXL" and done["prompt_alias"] is None
    c.execute("INSERT INTO prompts (hash, text, alias) VALUES (?, '', 'portraits')", (job["prompt_hash"],))
    c.execute("INSERT INTO aliases (kind, name, alias) VALUES ('model', 'juggernautXL', 'Jugger')")
    c.commit()
    snap = queue.snapshot(c, client)  # the jobs' summaries are cached; the names are not
    job, done = snap["pending"][0], snap["finished"][0]
    assert (job["prompt_alias"], job["model"], done["prompt_alias"], done["model"]) == ("portraits", "Jugger", "portraits", "Jugger")
    assert queue.snapshot(c, client, q="portraits")["total"] == 1


def test_workflow_for_comfyui_editor(env):
    """Dragged onto ComfyUI: the workflow with its layout when ComfyUI's editor queued it, else the graph."""
    c, fc, client, other = env
    plain = other.queue_prompt(graph(1))
    ui = {"last_node_id": 9, "nodes": [{"id": 3, "type": "KSampler"}], "links": []}
    edited = other._req("POST", "/prompt", {"prompt": graph(2), "extra_data": {"extra_pnginfo": {"workflow": ui}}})["prompt_id"]
    assert client.workflow_of(edited) == ui
    assert client.workflow_of(plain) == graph(1)
    fc.paused = False
    wait_done(fc, 2)
    assert client.workflow_of(edited) == ui and client.workflow_of(plain) == graph(1)  # from the history
    assert client.workflow_of("nope") is None


def test_naming_a_prompt_before_its_images(env):
    c, fc, client, other = env
    a, b = other.queue_prompt(graph(1)), other.queue_prompt(graph(2))
    assert queue.name_prompts(c, client, [a, b], "first look") == {"prompts": 1, "alias": "first look"}
    h = queue.snapshot(c, client)["pending"][0]["prompt_hash"]
    assert tuple(c.execute("SELECT alias, text IS NOT NULL FROM prompts WHERE hash=?", (h,)).fetchone()) == ("first look", 1)
    assert [j["prompt_alias"] for j in queue.snapshot(c, client)["pending"]] == ["first look", "first look"]
    assert queue.name_prompts(c, client, [a], "")["alias"] is None
    assert queue.name_prompts(c, client, ["nope"], "x")["prompts"] == 0


def test_pause_resume_and_stop_keep_the_running_job_at_the_top(env):
    c, fc, client, other = env
    fc.manager = True
    assert queue.set_paused(client, False) is False and fc.paused is False
    assert queue.set_paused(client, False) is False  # already playing: no toggle
    fc.run_seconds = 30
    first, second = other.queue_prompt(graph(1)), other.queue_prompt(graph(2))
    t0 = time.time()
    while not fc.running:
        assert time.time() - t0 < 5; time.sleep(0.02)
    out = queue.stop(client)
    assert out["stopped"] == first and out["requeued"] and fc.paused
    assert order(c, client) == [1, 2]  # the stopped job is back, ahead of the rest
    t0 = time.time()
    while fc.running:  # interrupted, and nothing new starts while paused
        assert time.time() - t0 < 5; time.sleep(0.02)
    assert first in fc.history and second not in fc.history
    assert queue.stop(client) == {"stopped": None, "requeued": None}


def test_pausing_needs_the_queue_manager(env):
    c, fc, client, other = env
    with pytest.raises(queue.QueueError):
        queue.set_paused(client, True)
