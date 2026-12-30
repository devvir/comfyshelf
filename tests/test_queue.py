"""ComfyShelf's own queue (jobqueue.py) and the Queue tab over it (queue.py): jobs in order, handed to the engine one
at a time; moving, pausing, stopping, cancelling; estimates; what survives a restart."""
import json
import time

import pytest

from app import comfy, db, dispatch, engines, events, families, jobqueue, queue
from app.anatomy import Anatomy
from tests.fake_comfy import FakeComfy


def graph(seed, model="SDXL/juggernautXL.safetensors", steps=20, size=1024, prompt=None):
    g = families.recipe("sdxl", "txt2img")
    a = Anatomy(g)
    if prompt is not None:
        a.set_prompt(g, "positive", {"text": prompt, "g": prompt, "l": prompt} if "g" in (a.text.get("positive") or {}) else {"text": prompt})
    a.set(g, "model", model)
    a.set(g, "seed", seed)
    a.set(g, "steps", steps)
    a.set_size(g, size, size)
    return g


@pytest.fixture
def env(tmp_path):
    import app.context  # noqa: F401 - the app's own database is opened when this is first loaded: before the test's, not in the middle of it
    events.load()  # what reacts to a job's end (the estimates): as in the app, whatever ran before this test. Before the database is opened: loading them opens the app's own
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    queue._info.clear()
    fc = FakeComfy(tmp_path / "out", run_seconds=0.05)
    srv = fc.serve()
    client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    c = db.connect()
    jobqueue.set_paused(c, True)  # jobs stay in line: the tests look at them there
    yield c, fc, client
    srv.shutdown()


def tick(c, client):
    jobqueue.tick(c, client)


def wait_done(c, client, n, timeout=10):
    """The queue run until n jobs are finished (ticking as the app's loop does)."""
    t0 = time.time()
    while c.execute("SELECT COUNT(*) FROM queue WHERE state IN ('done','failed','cancelled')").fetchone()[0] < n:
        assert time.time() - t0 < timeout, "jobs didn't finish"
        tick(c, client)
        time.sleep(0.02)


def started(fc, pid, timeout=5):
    """The engine picked the job up (its own thread does)."""
    t0 = time.time()
    while not (fc.running and fc.running[0] == pid):
        assert time.time() - t0 < timeout, "the engine didn't start it"
        time.sleep(0.02)


def order(c, client):
    return [j["seed"] for j in queue.snapshot(c, limit=500)["pending"]]


def test_pending_jobs_in_order_with_settings(env):
    c, fc, client = env
    for s in (1, 2, 3):
        jobqueue.add(c, graph(s))
    jobqueue.add(c, graph(9), front=True)
    snap = queue.snapshot(c)
    assert [j["seed"] for j in snap["pending"]] == [9, 1, 2, 3]
    j = snap["pending"][0]
    assert j["source"] == "ComfyShelf" and snap["paused"]
    assert (j["model"], j["steps"], j["size"], j["family"]) == ("juggernautXL", 20, "1024×1024", "sdxl")
    assert fc.pending == [] and fc.running is None  # nothing handed to the engine while paused


def test_a_job_without_a_prompt_is_named_by_its_template(env):
    c, fc, client = env
    g = {"1": {"class_type": "LoadVideo", "inputs": {"file": "shelf-0123456789abcdef.mp4"}, "_meta": {"title": "Video"}},
         "7:4": {"class_type": "SaveVideo", "inputs": {"video": ["1", 0], "filename_prefix": "video/ComfyUI"},
                 "_meta": {"title": "Save Video", "in": "Fix colours"}}}
    jobqueue.add(c, g)
    j = queue.snapshot(c)["pending"][-1]
    assert (j["positive"], j.get("model")) == ("Fix colours", None)


def test_the_engine_gets_one_job_at_a_time_under_its_id(env):
    c, fc, client = env
    ids = [jobqueue.add(c, graph(s)) for s in (1, 2, 3)]
    jobqueue.set_paused(c, False)
    tick(c, client)
    assert jobqueue.running(c)["id"] == ids[0] and len(fc.received) == 1
    tick(c, client)
    assert len(fc.received) == 1  # still running: nothing more handed over
    wait_done(c, client, 3)
    assert list(fc.history) == ids  # the engine ran them under our ids, in order
    snap = queue.snapshot(c)
    assert snap["running"] == [] and snap["pending"] == [] and [f["id"] for f in snap["finished"]] == ids[::-1]
    assert all(f["status"] == "done" and f["seconds"] > 0 for f in snap["finished"])


def test_moving(env):
    c, fc, client = env
    ids = [jobqueue.add(c, graph(s)) for s in (1, 2, 3, 4, 5)]
    jobqueue.move(c, [ids[3], ids[4]], "top")
    assert order(c, client) == [4, 5, 1, 2, 3]
    jobqueue.move(c, [ids[0]], "bottom")
    assert order(c, client) == [4, 5, 2, 3, 1]
    jobqueue.move(c, [ids[0], ids[2]], "before", ids[4])  # one block, in the order given
    assert order(c, client) == [4, 1, 3, 5, 2]
    jobqueue.move(c, [ids[3]], "after", ids[1])
    assert order(c, client) == [1, 3, 5, 2, 4]
    with pytest.raises(queue.QueueError):
        jobqueue.move(c, [ids[0]], "before", "nope")


def test_a_job_that_started_is_left_alone(env):
    c, fc, client = env
    a, b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    fc.run_seconds = 5
    jobqueue.set_paused(c, False)
    tick(c, client)  # a runs
    r = jobqueue.move(c, [a, b], "top")
    assert r["skipped"] == 1 and order(c, client) == [2]
    fc.interrupted.add(a)


def test_cancel_pending_and_running(env):
    c, fc, client = env
    a, b, d = (jobqueue.add(c, graph(s)) for s in (1, 2, 3))
    jobqueue.cancel(c, client, [b, d])
    assert order(c, client) == [1]
    fc.run_seconds = 5
    jobqueue.set_paused(c, False)
    tick(c, client)
    started(fc, a)
    jobqueue.cancel(c, client, [a])  # running: interrupted
    wait_done(c, client, 3)
    assert {f["id"]: f["status"] for f in queue.snapshot(c)["finished"]} == {a: "error", b: "error", d: "error"}
    assert jobqueue.clear(c) == 0


def test_estimates_from_finished_jobs(env):
    c, fc, client = env
    jobqueue.set_paused(c, False)
    for s in (1, 2):
        jobqueue.add(c, graph(s, steps=20))
    wait_done(c, client, 2)
    jobqueue.set_paused(c, True)
    jobqueue.add(c, graph(3, steps=20))
    jobqueue.add(c, graph(4, steps=40))
    jobqueue.add(c, graph(5, model="SDXL/other.safetensors", steps=20, size=512))
    snap = queue.snapshot(c)
    e = [j["estimate"] for j in snap["pending"]]
    assert e[0] and abs(e[1] / e[0] - 2) < 0.01  # same model, twice the steps
    assert e[2] and abs(e[2] / e[0] - 0.25) < 0.01  # another model: everyone's rate, a quarter of the pixels
    assert snap["pending"][1]["starts"] == pytest.approx(snap["pending"][0]["starts"] + e[0])
    assert snap["done_at"] == pytest.approx(snap["pending"][0]["starts"] + sum(e))
    assert [f["status"] for f in snap["finished"]] == ["done", "done"] and snap["finished"][0]["seconds"] > 0


def test_duplicates(env):
    c, fc, client = env
    a = jobqueue.add(c, graph(1))
    b = jobqueue.add(c, graph(2))
    g = graph(1)
    g["1"] = dict(g["1"]); g["1"]["_meta"] = {"title": "renamed"}  # cosmetic: still the same job
    d = jobqueue.add(c, g)
    c.execute("INSERT INTO images (path, sha256, size, mtime_ns, gen_sig) VALUES ('x.png', 'h', 1, 1, ?)", (queue.workflow.signature(graph(2)),))
    jobs = {j["id"]: j for j in queue.snapshot(c)["pending"]}
    assert (jobs[a]["dup_of"], jobs[d]["dup_of"], jobs[b]["dup_of"]) == (None, a, None)
    assert jobs[b]["made"] and not jobs[a]["made"]


def test_pages_filter_groups_and_steps(env):
    c, fc, client = env
    ids = [jobqueue.add(c, graph(s, model=f"SDXL/{'alpha' if s % 2 else 'bravo'}.safetensors")) for s in range(1, 8)]
    snap = queue.snapshot(c, limit=3)
    assert ([j["seed"] for j in snap["pending"]], snap["total"], snap["shown"]) == ([1, 2, 3], 7, 7)
    assert json.loads(queue.snapshot(c, ids_of="")) == ids  # every page's ids, for selecting them all (as the database's JSON)
    assert [j["seed"] for j in queue.snapshot(c, offset=6, limit=3)["pending"]] == [7]
    f = queue.snapshot(c, q="ALPHA")
    assert [j["seed"] for j in f["pending"]] == [1, 3, 5, 7] and f["shown"] == 4 and f["total"] == 7
    assert [j["pos"] for j in f["pending"]] == [1, 3, 5, 7]  # places in the queue, filtered or not
    assert [j["pos"] for j in queue.snapshot(c, sort="seed", desc=True, limit=2)["pending"]] == [7, 6]
    took = queue.snapshot(c, sort="takes", limit=2)  # a sort that reads no description: the page's jobs still have theirs
    assert len(took["pending"]) == 2 and all(j["seed"] and j["model"] for j in took["pending"])
    g = queue.snapshot(c, group="model")
    assert [j["seed"] for j in g["pending"]] == [1, 3, 5, 7, 2, 4, 6] and [(x["key"], x["count"]) for x in g["groups"]] == [("alpha", 4), ("bravo", 3)]
    assert queue.snapshot(c, group="model", ids_of="bravo") == [ids[1], ids[3], ids[5]]  # one group's
    jobqueue.move(c, [ids[2], ids[3]], "up")  # past the nearest job that isn't moving
    assert order(c, client) == [1, 3, 4, 2, 5, 6, 7]
    jobqueue.move(c, [ids[0]], "down")
    assert order(c, client) == [3, 1, 4, 2, 5, 6, 7]
    assert jobqueue.move(c, [ids[6]], "down") == {"moved": 0, "skipped": 0}


def test_sorting_the_list_not_the_queue(env):
    c, fc, client = env
    for s, steps in ((5, 30), (2, 20), (9, 25)):
        jobqueue.add(c, graph(s, steps=steps))
    assert [j["seed"] for j in queue.snapshot(c, sort="seed")["pending"]] == [2, 5, 9]
    assert [j["seed"] for j in queue.snapshot(c, sort="settings", desc=True)["pending"]] == [5, 9, 2]
    assert order(c, client) == [5, 2, 9]  # the queue itself is as it was


def test_moving_a_sorted_selection(env):
    """Selected in a sorted list and moved: one block, in the order seen; up/down go by the head."""
    c, fc, client = env
    q = {s: jobqueue.add(c, graph(s)) for s in (3, 4, 1, 2, 5)}
    jobqueue.move(c, [q[2], q[3]], "top")  # sorted by seed: 2 above 3
    assert order(c, client) == [2, 3, 4, 1, 5]
    jobqueue.move(c, [q[1], q[3]], "down")  # 1 is furthest down: past 5, with 3 right behind it in the order seen
    assert order(c, client) == [2, 4, 5, 1, 3]
    jobqueue.move(c, [q[5], q[2]], "up")  # 2 is at the top: the block gathers there, as seen
    assert order(c, client) == [5, 2, 4, 1, 3]
    assert jobqueue.move(c, [q[5], q[2]], "up") == {"moved": 0, "skipped": 0}  # already there


def test_names_given_later_show_at_once(env):
    c, fc, client = env
    jobqueue.set_paused(c, False)
    jobqueue.add(c, graph(1))
    wait_done(c, client, 1)
    jobqueue.set_paused(c, True)
    jobqueue.add(c, graph(2))
    snap = queue.snapshot(c)
    job, done = snap["pending"][0], snap["finished"][0]
    assert job["prompt_alias"] is None and job["model"] == "juggernautXL" and done["prompt_alias"] is None
    c.execute("INSERT OR IGNORE INTO prompts (hash, text) VALUES (?, '')", (job["prompt_hash"],))
    from app import labels
    labels.name_prompts(c, 0, [job["prompt_hash"]], "portraits")
    c.execute("INSERT INTO aliases (kind, name, alias) VALUES ('model', 'juggernautXL', 'Jugger')")
    c.commit()
    snap = queue.snapshot(c)  # the jobs' summaries are cached; the names are not
    job, done = snap["pending"][0], snap["finished"][0]
    assert (job["prompt_alias"], job["model"], done["prompt_alias"], done["model"]) == ("portraits", "Jugger", "portraits", "Jugger")
    assert queue.snapshot(c, q="portraits")["total"] == 1


def test_workflow_for_comfyui_editor(env):
    """Dragged onto ComfyUI: the workflow with its layout when the canvas queued it, else the graph."""
    c, fc, client = env
    plain = jobqueue.add(c, graph(1))
    ui = {"last_node_id": 9, "nodes": [{"id": 3, "type": "KSampler"}], "links": []}
    edited = jobqueue.add(c, graph(2), workflow=ui)
    assert jobqueue.workflow_of(c, edited) == ui and jobqueue.workflow_of(c, plain) is None and jobqueue.graph_of(c, plain) == jobqueue.in_space(graph(1), ":root:", plain)
    jobqueue.set_paused(c, False)
    wait_done(c, client, 2)
    assert jobqueue.workflow_of(c, edited) == ui  # kept once done
    assert fc.history[edited]["prompt"][3]["extra_pnginfo"]["workflow"] == ui  # the engine got it: it goes into the image
    assert jobqueue.graph_of(c, "nope") is None


def test_naming_a_prompt_before_its_images(env):
    """A collection given to queued jobs is their prompt's, recorded before any image of it exists."""
    c, fc, client = env
    a, b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    from app import labels
    labels.apply(c, [], [], [a, b], "first look")
    h = queue.snapshot(c)["pending"][0]["prompt_hash"]
    assert c.execute("SELECT text IS NOT NULL FROM prompts WHERE hash=?", (h,)).fetchone()[0] == 1
    assert labels.prompt_collection(c, 0, h) == "first look"
    assert [j["prompt_alias"] for j in queue.snapshot(c)["pending"]] == ["first look", "first look"]
    labels.apply(c, [], [], [a], None)
    assert labels.prompt_collection(c, 0, h) is None
    labels.apply(c, [], [], ["nope"], "x")  # not a job: nothing happens


def test_pause_resume_and_stop_keep_the_running_job_at_the_top(env):
    c, fc, client = env
    fc.run_seconds = 30
    first, _second = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    assert jobqueue.set_paused(c, False, client) is False
    started(fc, first)  # resumed: handed over at once
    out = jobqueue.stop(c, client)
    assert out == {"stopped": first, "requeued": first, "all": [first]} and jobqueue.paused(c)
    assert order(c, client) == [1, 2] and fc.running is None  # interrupted, back ahead of the rest; nothing starts
    assert first not in fc.history  # its interrupted run isn't its end
    assert jobqueue.stop(c, client) == {"stopped": None, "requeued": None, "all": []}
    fc.run_seconds = 0.05
    jobqueue.set_paused(c, False, client)
    wait_done(c, client, 2)
    assert [f["status"] for f in queue.snapshot(c)["finished"]] == ["done", "done"]


def test_the_queue_survives_an_engine_restart(env):
    c, fc, client = env
    fc.run_seconds = 30
    a, _b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    jobqueue.set_paused(c, False)
    tick(c, client)
    assert jobqueue.running(c)["id"] == a
    with fc.lock:  # the engine restarted: it forgot everything
        fc.interrupted.add(a)
    t0 = time.time()
    while fc.running:
        assert time.time() - t0 < 5; time.sleep(0.02)
    with fc.lock:
        fc.history.clear()
    tick(c, client)
    assert jobqueue.running(c) and jobqueue.running(c)["id"] == a and order(c, client) == [2]  # a again, first; b after it


def test_a_cancelled_job_whose_engine_restarted_is_cancelled_not_run_again(env):
    """Cancelled while its engine was going down (out of memory): the engine comes back with no trace of the job. A
    lost job goes back first in line; a lost job that was cancelled must not (it ran again at every cancel)."""
    c, fc, client = env
    fc.run_seconds = 30
    a, _b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    jobqueue.set_paused(c, False)
    tick(c, client)
    assert jobqueue.running(c)["id"] == a
    t0 = time.time()
    while not fc.running:  # the engine has started it
        assert time.time() - t0 < 5; time.sleep(0.02)
    jobqueue.cancel(c, client, [a])
    while fc.running:
        assert time.time() - t0 < 5; time.sleep(0.02)
    with fc.lock:  # the engine restarted: it forgot everything, the interruption too
        fc.history.clear()
    tick(c, client)
    assert c.execute("SELECT state FROM queue WHERE id = ?", (a,)).fetchone()[0] == "cancelled"
    assert a not in jobqueue.stopping and a not in jobqueue._lost
    tick(c, client)
    assert jobqueue.running(c)["id"] == _b  # the next job, not the cancelled one again


def test_a_cancelled_job_still_at_work_is_told_to_stop_again(env, monkeypatch):
    """The engine did not hear the first telling (it did not answer in time): the job ran to its end with Cancel
    already pressed. The queue's worker tells it again while it is still at work."""
    c, fc, client = env
    fc.run_seconds = 30
    a = jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    tick(c, client)
    t0 = time.time()
    while not fc.running:
        assert time.time() - t0 < 5; time.sleep(0.02)
    real = comfy.Client.interrupt
    monkeypatch.setattr(comfy.Client, "interrupt", lambda self, pid: (_ for _ in ()).throw(comfy.ComfyError("ComfyUI is not reachable")))
    with pytest.raises(comfy.ComfyError):
        jobqueue.cancel(c, client, [a])
    monkeypatch.setattr(comfy.Client, "interrupt", real)
    tick(c, client)
    assert fc.running  # told a moment ago: not at every round
    jobqueue._told[a] -= jobqueue.TELL_AGAIN + 1
    tick(c, client)
    while fc.running:
        assert time.time() - t0 < 5; time.sleep(0.02)
    tick(c, client)
    assert c.execute("SELECT state FROM queue WHERE id = ?", (a,)).fetchone()[0] == "cancelled"


def test_a_job_whose_engine_keeps_restarting_under_it_fails_after_a_few_times(env):
    """An engine killed for lack of memory restarts, and its job went back first in line: the same job took it down
    again, for good. After LOST_AT_MOST returns the job has failed, saying why, and the next job runs."""
    c, fc, client = env
    fc.run_seconds = 30
    g = graph(1)
    decode = next(k for k, n in g.items() if n["class_type"] == "VAEDecode")
    g[decode]["_meta"] = {"title": "Decode"}
    # its engine's process: 41 GB as last looked at, 45 GB at most, during the decode (the engine says)
    fc.state = {"card": {"total": 32 * 2 ** 30, "used": 0}, "models": [], "ram": 41 * 2 ** 30, "ram_most": {"node": decode, "ram": 45 * 2 ** 30}}
    a, b = jobqueue.add(c, g), jobqueue.add(c, graph(2))
    jobqueue.set_paused(c, False)
    for lost in range(jobqueue.LOST_AT_MOST + 1):
        tick(c, client)
        assert jobqueue.running(c)["id"] == a, lost
        started(fc, a)
        tick(c, client)  # at work: what its engine holds is seen
        with fc.lock:
            fc.interrupted.add(a)
        t0 = time.time()
        while fc.running:
            assert time.time() - t0 < 5; time.sleep(0.02)
        with fc.lock:
            fc.history.clear()
    for e in jobqueue.engines.machine or []:  # (a card that failed jobs is set aside for a while: not what is tested here)
        e.aside_until = 0
    tick(c, client)
    row = c.execute("SELECT state, error FROM queue WHERE id = ?", (a,)).fetchone()
    assert row["state"] == "failed" and "stopped" in row["error"], dict(row)
    assert "most likely for lack of memory. Its engine held up to 45 GB of the machine's" in row["error"], row["error"]  # what tells why
    assert "The most was held during the step “Decode” (VAEDecode)." in row["error"], row["error"]  # and which step took it
    tick(c, client)
    assert jobqueue.running(c)["id"] == b


def test_a_job_finishing_while_the_queue_looks_is_done_not_sent_again(env):
    """The engine finishes the running job between the queue's two questions (is it in your history? is it still
    queued?): it is done. It was taken for lost and sent again, and ComfyUI made the same image twice."""
    c, fc, client = env
    a = jobqueue.add(c, graph(1))
    c.execute("UPDATE queue SET state = 'running', started_at = ? WHERE id = ?", (time.time(), a))
    c.commit()

    class Racing:  # the job ends right after the first question, whichever it is
        def __init__(self):
            self.over = False

        def _then(self):
            was, self.over = self.over, True
            return was

        def history(self, pid):
            return {"status": {"status_str": "success"}} if self._then() else None

        def queue(self):
            return ([], []) if self._then() else ([a], [])

        def queue_prompt(self, *a, **k):
            raise AssertionError("the job was sent to the engine again")

    tick(c, Racing())
    tick(c, Racing())  # the next look, the job long over
    assert c.execute("SELECT state FROM queue WHERE id = ?", (a,)).fetchone()[0] == "done"


def test_a_job_the_engine_refuses_fails_and_the_next_runs(env):
    c, fc, client = env
    a, b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    fc.reject = {"error": {"type": "invalid_prompt", "message": "Cannot execute because a node is missing the class_type property."}, "node_errors": {}}
    jobqueue.set_paused(c, False)
    tick(c, client)
    assert c.execute("SELECT state FROM queue WHERE id=?", (a,)).fetchone()[0] == "failed"
    fc.reject = None
    wait_done(c, client, 2)
    assert {f["id"]: f["status"] for f in queue.snapshot(c)["finished"]} == {a: "error", b: "done"}


def test_the_engine_down_changes_nothing(env):
    c, fc, client = env
    jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    dead = comfy.Client("http://127.0.0.1:9")
    tick(c, dead)
    assert jobqueue.running(c) is None and order(c, dead) == [1]
    snap = queue.snapshot(c)
    assert snap["total"] == 1 and not snap["paused"]


def test_an_image_being_generated_is_the_newest_by_date(env):
    """A job that runs has a row of the gallery, dated from when the job started: sorted by date, the one being
    generated comes before images that finished while it waited. A job that waits has no row: read as the image
    it will be (waiting.py), it dates from when it was queued."""
    from app import placeholders, waiting
    c, fc, client = env
    fc.run_seconds = 30  # the first job keeps running
    a = jobqueue.add(c, graph(41))
    b = jobqueue.add(c, graph(42))
    assert not c.execute("SELECT 1 FROM images").fetchone()  # queued: nothing in the library
    c.execute("UPDATE queue SET created_at = created_at - 1000 WHERE id IN (?, ?)", (a, b))
    c.commit()
    jobqueue.set_paused(c, False, client)  # the first is handed to the engine
    jobqueue.tick(c, client)
    made = lambda pid: c.execute("SELECT made_at FROM images WHERE sha256 = ?", (placeholders.sha_of(pid),)).fetchone()  # noqa: E731
    row = lambda pid: c.execute("SELECT state, started_at, created_at FROM queue WHERE id = ?", (pid,)).fetchone()  # noqa: E731
    assert row(a)["state"] == "running" and made(a)[0] == row(a)["started_at"] > row(a)["created_at"]
    assert row(b)["state"] == "waiting" and made(b) is None
    there = c.execute(f"SELECT id, sha256, made_at, seed FROM {waiting.table(c)}").fetchall()
    assert [(r["sha256"], r["made_at"], r["seed"]) for r in there] == [(placeholders.sha_of(b), row(b)["created_at"], 42)] and there[0]["id"] < 0


def test_an_image_being_generated_stays_newer_than_images_that_finish_while_it_runs(env):
    """With two engines, one job may finish while another runs: the one running still comes first by date, both when
    it starts after that image and when that image arrives while it runs."""
    from app import placeholders
    from app.states import IMG
    c, fc, client = env
    fc.run_seconds = 30
    a = jobqueue.add(c, graph(41))
    jobqueue.set_paused(c, False, client)
    jobqueue.tick(c, client)
    made = lambda pid: c.execute("SELECT made_at FROM images WHERE sha256 = ?", (placeholders.sha_of(pid),)).fetchone()[0]  # noqa: E731
    later = made(a) + 120
    c.execute("INSERT INTO images(sha256, path, size, mtime_ns, missing, made_at, profile) VALUES ('done', '/x.png', 1, 0, ?, ?, 0)", (IMG.PRESENT, later))
    assert made(a) > later  # moved up with it, just ahead
    first = c.execute(f"SELECT sha256 FROM images WHERE missing IN ({IMG.PRESENT}, {IMG.QUEUED}) ORDER BY made_at DESC, id DESC").fetchone()[0]
    assert first == placeholders.sha_of(a)


def test_a_job_s_own_values_are_its_queued_row_s(env):
    """What a job gives its image of its own (stars, how it was enhanced) is kept as the own values of its queued row,
    and nowhere else. What is a prompt's (a collection, plain tags) is not a job's to keep. None: taken off."""
    from app import jobvalues, placeholders
    from app.attributes import storage
    c, fc, client = env
    pid = jobqueue.add(c, graph(7))
    assert jobvalues.of(c, pid) == {}
    assert jobvalues.give(c, pid, 0, {"stars": 4, "collection": "people", "tags": ["a"]})  # the row is made for a job just queued
    assert jobvalues.of(c, pid) == {"stars": 4}
    assert storage.image_values(c, "stars", 0, placeholders.sha_of(pid)) == [4]  # an image's own value like any other
    assert jobvalues.give(c, pid, 0, {"enhanced": "face"})  # what was done to it: its own
    assert jobvalues.of_many(c, [pid, "gone"]) == {pid: {"stars": 4, "enhanced": "face"}, "gone": {}}
    jobvalues.give(c, pid, 0, {"stars": None})
    assert jobvalues.of(c, pid) == {"enhanced": "face"}
    assert jobvalues.give(c, "gone", 0, {"stars": 2}) is False  # no such job waiting: nothing kept


def test_cancelling_leaves_ended_jobs_as_they_ended_and_a_slow_page_is_told_to_read_again(env):
    import asyncio

    from app import events
    c, fc, client = env
    done, a, b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2)), jobqueue.add(c, graph(3))
    c.execute("UPDATE queue SET state = 'done', finished_at = 1 WHERE id = ?", (done,))
    c.commit()
    heard: list = []
    listen = events.on("job.ended")(lambda e: heard.append((e.data["id"], e.data["state"])))
    assert jobqueue.cancel(c, client, [done, a, "no-such-job"]) == {"cancelled": 1}  # only the one that was waiting
    assert c.execute("SELECT state FROM queue WHERE id = ?", (done,)).fetchone()[0] == "done"
    assert jobqueue.clear(c) == 1 and jobqueue.count_waiting(c) == 0 and not jobqueue.busy(c) and jobqueue.next_waiting(c) is None
    events.drain()
    events._listeners["job.ended"].remove(listen)
    assert heard == [(a, "cancelled"), (b, "cancelled")]  # each said once
    # a page a thousand events behind: what waits for it is dropped, and it is told once to read everything again
    q: asyncio.Queue = asyncio.Queue(maxsize=3)
    for n in range(5):
        events._offer(q, events.Event("job.ended", 0, {"id": str(n)}))
    assert [q.get_nowait().name for _ in range(q.qsize())] == [events.RESYNC, "job.ended"]


def test_a_job_s_files_say_what_it_has_when_it_is_handed_over(env):
    """A canvas job queued with collection Alpha: its prompt's. Changed to Beta while it waits, the engine is handed
    Beta for each output node (what the files say), and its image, arriving in its queued row, has its prompt's. A
    file no job of this space made is filed by what it says, where its prompt has none."""
    import json
    from app import attributes, comfymeta, jobvalues, labels, placeholders, workflow
    from app.attributes import creation, storage
    from tests.samples import graph as sample
    c = env[0]
    g = sample(seed=5)
    save = next(k for k, n in g.items() if n["class_type"] == "SaveImage")
    pid = jobqueue.add(c, g)
    creation.queued(c, pid, g, {"collection": "Alpha"}, 0)
    jobvalues.give(c, pid, 0, {"stars": 3})
    row = lambda: c.execute("SELECT * FROM queue WHERE id=?", (pid,)).fetchone()  # noqa: E731
    h = comfymeta.parse_graph(json.loads(row()["graph"]))["prompt_hash"]
    assert labels.prompt_collection(c, 0, h) == "Alpha" and jobvalues.of(c, pid) == {"stars": 3}
    assert "comfyshelf" not in json.dumps(json.loads(row()["extra"] or "{}"))  # nothing of it kept in the job
    a = attributes.get("collection")
    a.hooks.set(a, c, {"prompts": [], "images": [], "jobs": [pid]}, "Beta", False)  # as PUT /api/attributes/collection/values does
    assert jobqueue._handed(c, row())["extra_pnginfo"]["comfyshelf"] == {"labels": {jobqueue.mark(save): {"collection": "Beta"}}}  # a rating is its user's: not said by the file
    sig = workflow.signature(json.loads(row()["graph"]))
    assert placeholders.arrived(c, sig, 0, {"sha256": "sha-9", "missing": 0, "path": "x/cs-9_00001_.png"}) is None  # it waits: no row is its
    c.execute("UPDATE queue SET state = 'running', started_at = 5 WHERE id = ?", (pid,))
    placeholders.sync(c)  # it runs: its row, with what the job was given while it waited
    iid = placeholders.arrived(c, sig, 0, {"sha256": "sha-9", "missing": 0, "path": "x/cs-9_00001_.png"})
    c.commit()
    assert iid is not None  # ours: the queued row became the image
    assert storage.image_values(c, "stars", 0, "sha-9") == [3] and storage.image_values(c, "collection", 0, "sha-9") in (None, [])
    assert labels.prompt_collection(c, 0, h) == "Beta"
    assert placeholders.arrived(c, "another-signature", 0, {"sha256": "sha-x"}) is None  # not a job of ours: the file says
    c.execute("INSERT OR IGNORE INTO prompts (profile, hash, text) VALUES (0, 'ph-new', 'x')")
    creation.arrived(c, "sha-x", "ph-new", 0, {"collection": "Gamma", "tags": ["t"], "enhanced": "face"})
    creation.arrived(c, "sha-y", h, 0, {"collection": "Gamma"})
    c.commit()
    assert labels.prompt_collection(c, 0, "ph-new") == "Gamma" and storage.prompt_values(c, "tags", 0, "ph-new") == ["t"]
    assert storage.image_values(c, "tags", 0, "sha-x") is None and storage.image_values(c, "enhanced", 0, "sha-x") == ["face"]
    assert labels.prompt_collection(c, 0, h) == "Beta"  # a prompt that has one keeps it


def test_a_job_the_engine_took_while_the_answer_was_lost_is_not_sent_again(env, monkeypatch):
    """POST /prompt timed out after the engine took the job: the next tick finds it in the engine and counts it as
    running, instead of sending it a second time."""
    c, fc, client = env
    jobqueue.set_paused(c, False)
    sent: list = []
    real = client.queue_prompt

    def lost(*a, **k):
        sent.append(k.get("prompt_id"))
        real(*a, **k)
        raise comfy.ComfyError("ComfyUI not reachable: timed out")  # as a timeout reads
    monkeypatch.setattr(client, "queue_prompt", lost)
    fc.paused = True  # the engine holds it: still in its queue at the next tick
    pid = jobqueue.add(c, graph(1))
    tick(c, client)
    assert c.execute("SELECT state FROM queue WHERE id=?", (pid,)).fetchone()[0] == "waiting"
    tick(c, client)
    assert c.execute("SELECT state FROM queue WHERE id=?", (pid,)).fetchone()[0] == "running" and sent == [pid]
    fc.paused = False
    wait_done(c, client, 1)
    assert sent == [pid] and c.execute("SELECT state FROM queue WHERE id=?", (pid,)).fetchone()[0] == "done"


def test_an_engine_that_does_not_answer_holds_up_the_tick_not_new_jobs(env, monkeypatch):
    """The engine takes connections and never answers: a tick waits on it, while adding a job, cancelling one and
    reading the queue go on at once."""
    import threading
    c, fc, client = env
    jobqueue.set_paused(c, False)
    hang = threading.Event()

    def stuck(*a, **k):
        hang.wait(5)
        raise comfy.ComfyError("ComfyUI not reachable: timed out")
    monkeypatch.setattr(client, "queue", stuck)
    t = threading.Thread(target=lambda: jobqueue.tick(db.connect(), client))
    t.start()
    time.sleep(0.2)  # the tick is waiting on the engine now
    try:
        t0 = time.time()
        pid = jobqueue.add(c, graph(2))
        jobqueue.cancel(c, client, [pid])
        jobqueue.tick(c, client)  # a second tick meanwhile: none (the one running is it)
        assert time.time() - t0 < 1
    finally:
        hang.set()
        t.join()


def test_a_job_and_what_was_sent_are_written_together(env):
    """No moment exists where the job is in the queue and its submission is not: a tick on another connection could
    hand the engine the job, and its images arrive with nothing to say where they came from."""
    c, fc, client = env
    seen = []

    def also(pid):
        import sqlite3
        other = sqlite3.connect(db._path)  # another connection, as a tick's thread has
        seen.append(other.execute("SELECT 1 FROM queue WHERE id = ?", (pid,)).fetchone())
        other.close()
        c.execute("INSERT INTO submissions (prompt_id, gen_sig, created, kind) VALUES (?, 'x', 0, 'task')", (pid,))
    pid = jobqueue.add(c, graph(3), also=also)
    assert seen == [None]
    assert c.execute("SELECT 1 FROM submissions WHERE prompt_id = ?", (pid,)).fetchone()


def test_by_size_each_size_is_one_run_of_rows():
    """Two sizes with the same number of pixels (832×1216 and 1216×832) are not mixed: smaller first, then by width."""
    from app.queue import SORTS
    jobs = [{"size": s} for s in ("1216×832", "832×1216", "1024×1024", "1216×832", "512×512", "832×1216", None)]
    assert [j["size"] for j in sorted(jobs, key=SORTS["size"])] == [None, "512×512", "832×1216", "832×1216", "1216×832", "1216×832", "1024×1024"]


def test_a_waiting_job_is_only_in_the_queue(env):
    """A job that waits writes nothing to the library, at the moment it is queued or at any tick. Read as the image
    it will be, it has its settings and its prompt's values. A collection only waiting jobs have is listed."""
    from app import counts, labels, placeholders, waiting
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    pid = jobqueue.add(c, graph(77, size=832))
    jobqueue.queued(c)
    tick(c, client)
    assert not c.execute("SELECT 1 FROM images").fetchone() and placeholders.sync(c) is False
    row = c.execute(f"SELECT * FROM {waiting.table(c)}").fetchone()
    assert row["missing"] == placeholders.QUEUED and row["seed"] == 77 and (row["width"], row["height"]) == (832, 832)
    assert waiting.jobs_of(c, [row["id"], 5], 0) == {row["id"]: pid} and jobqueue.image_of(c, c.execute("SELECT * FROM queue").fetchone()) == row["id"]
    assert jobqueue.prompts_of(c, [pid]) == [row["prompt_hash"]]  # its prompt, known from the job
    labels.set_prompts(c, [row["prompt_hash"]], "brand/new", profile=0); c.commit()
    assert {"name": "brand/new", "n": 0} in labels.collections(c)  # a collection only waiting jobs have: listed, to filter by
    assert not counts.of(c, "image", profile=0).get("all")  # not a file
    jobqueue.cancel(c, client, [pid])
    assert not c.execute(f"SELECT 1 FROM {waiting.table(c)}").fetchone()


def test_a_waiting_job_s_own_values_go_with_it(env):
    """Stars given to a job that waits are kept under the name its row will have. Cancelled, the job loses them;
    started, its row has them; stopped to run later, it keeps them though its row goes."""
    from app import jobvalues, placeholders
    from app.attributes import storage
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    a, b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    for pid in (a, b):
        assert jobvalues.give(c, pid, 0, {"stars": 4})
    c.commit()
    jobqueue.cancel(c, client, [a])
    assert storage.image_values(c, "stars", 0, placeholders.sha_of(a)) is None
    c.execute("UPDATE queue SET state = 'running', started_at = 5 WHERE id = ?", (b,))
    assert placeholders.sync(c) and c.execute("SELECT 1 FROM images WHERE sha256 = ?", (placeholders.sha_of(b),)).fetchone()
    c.execute("UPDATE queue SET state = 'waiting', started_at = NULL WHERE id = ?", (b,))
    assert placeholders.sync(c) and not c.execute("SELECT 1 FROM images").fetchone()
    assert storage.image_values(c, "stars", 0, placeholders.sha_of(b)) == [4]


def test_a_collection_nothing_uses_can_be_deleted(env):
    """A collection prompts are filed under, with no image (in the trash too) and no waiting job in it: offered for
    deleting after images are deleted for good; deleting it takes it off the prompts."""
    from app import comfymeta, labels
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    g = graph(5)
    pid = jobqueue.add(c, g)
    h = comfymeta.parse_graph(g)["prompt_hash"]
    c.execute("INSERT OR IGNORE INTO prompts (profile, hash, text) VALUES (0, ?, 'x')", (h,))
    labels.set_prompts(c, [h], "soon/empty", ["kept"], profile=0); c.commit()
    assert labels.unused(c, 0, ["soon/empty"]) == []  # a waiting job is in it
    assert labels.forget_prompts(c, 0, [h]) == 0  # waiting: its prompt keeps everything
    jobqueue.cancel(c, client, [pid])
    tick(c, client)
    assert labels.unused(c, 0, ["soon/empty", "default", ""]) == ["soon/empty"]
    assert labels.forget(c, 0, ["soon/empty"]) == ["soon/empty"] and labels.prompt_collection(c, 0, h) is None
    assert labels.forget_prompts(c, 0, [h]) == 1  # nothing left of it: the prompt and its tags go
    assert not c.execute("SELECT 1 FROM attribute_values WHERE kind = 'prompt' AND target = ?", (h,)).fetchone()


def test_queueing_many_jobs_does_not_wait_on_the_ticking_queue(tmp_path, monkeypatch):
    """A New task of hundreds of jobs is one change to the queue. It used to write to the database, then wait for
    the queue's lock, while a tick held that lock and waited to write: each stuck on the other for half a minute."""
    import threading
    import time as _time
    from tests import test_web as T
    from tests.asking import ask
    from tests.samples import make_demo
    from tests.fake_comfy import FakeComfy
    from fastapi.testclient import TestClient
    from app import comfy, context, jobqueue, db
    import app.web as web
    make_demo(T.TMP / "images")
    fc = FakeComfy(T.TMP / "images" / ".staging")
    fc.paused = True
    srv = fc.serve()
    monkeypatch.setattr(context, "comfy_client", comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}"))
    stop = threading.Event()

    def ticking():  # the queue's worker, as fast as it can
        while not stop.is_set():
            db.owned(lambda: jobqueue.tick(db.connect(), context.comfy_client))()
    try:
        with TestClient(web.app) as c:
            c.post("/api/jobs/scan")
            T._wait(c)
            ids = [i["id"] for i in c.get("/api/images", params={"limit": 500, "meta": "with"}).json()["items"]][:12]
            t = threading.Thread(target=ticking, daemon=True)
            t.start()
            began = _time.time()
            r = ask(c, "/api/gen/submit", {"image_ids": ids, "seed_mode": "list", "seed_spec": "77001-77020", "settings": {"steps": 9}})
            took = _time.time() - began
            stop.set()
            t.join(5)
            assert r["sent"] >= 100 and took < 15, (r["sent"], took)  # (images that would make the same job count once)
            queued = c.post("/api/gen/plan", json={"image_ids": ids, "seed_mode": "list", "seed_spec": "77001-77020", "settings": {"steps": 9}}).json()
            assert queued["send"] == 0 and queued["queued"] == r["sent"]
            c.post("/api/queue/clear")
    finally:
        stop.set()
        srv.shutdown()


def test_the_queue_search_finds_words_in_any_case_and_any_order_in_all_a_job_says():
    from app import queue
    j = {"positive": "Niña en un Café, luz cálida", "negative": "Blurry", "model": "juggernautXL_ragnarok", "model_alias": "Juggernaut", "sampler": "lcm",
         "scheduler": "sgm_uniform", "loras": [{"name": "dmd2_sdxl_4step", "alias": "DMD2"}], "source": "ComfyShelf", "seed": 42, "prompt_hash": "abc123", "size": "832×1216"}
    for q in ("café", "CAFÉ", "NIÑA", "niña café", "Café Niña", "LCM", "blurry", "JUGGERNAUT lcm", "dmd2", "#ABC", "42", "832×1216"):
        assert queue.found(q, j), q
    for q in ("cafe", "niña playa", "euler"):  # another word (an accent is a letter of its own), or one not there
        assert not queue.found(q, j), q
    # a word of one or two letters: a number is one of the job's numbers and nothing else; another is looked for in
    # all but the prompts (names, files, settings), whose text takes three letters
    assert not queue.found("83", j) and not queue.found("12", j) and queue.found("42 lcm", j | {"steps": 8, "cfg": 1})
    assert queue.found("8 1", j | {"steps": 8, "cfg": 1.0}) and not queue.found("9", j | {"steps": 8})
    named = j | {"prompt_alias": "outdoors/dresses red", "positive": "a/b testing o/d zq"}
    assert queue.found("o/d", named) and queue.found("ou/dr re", named) and queue.found("lc ×1", named) and queue.found("#a", named)
    assert not queue.found("a/b", named) and not queue.found("zq", named) and not queue.found("#b", named) and not queue.found("x/", named)
    assert queue.found("out/d", named) and queue.found("test", named)
    assert queue.short_words("ZE out/dre p/c 7 #a cat x/") == ["ze", "p/c", "#a", "x/"]  # the Queue names these: not looked for in the prompts


# ---------------------------------------------------------------- several engines (notes/multi-gpu.md)
@pytest.fixture
def two(tmp_path):
    """Two engines, as a machine with two cards has."""
    import app.context  # noqa: F401
    events.load()
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    queue._info.clear()
    fcs = [FakeComfy(tmp_path / f"out{i}", run_seconds=0.3) for i in range(2)]
    srvs = [fc.serve() for fc in fcs]
    all_ = engines.Engines([engines.Engine(f"gpu{i}", comfy.Client(f"http://127.0.0.1:{s.server_address[1]}")) for i, s in enumerate(srvs)])
    c = db.connect()
    jobqueue.set_paused(c, True)
    yield c, fcs, all_
    for s in srvs:
        s.shutdown()


def on(c, pid):
    return c.execute("SELECT engine FROM queue WHERE id = ?", (pid,)).fetchone()[0]


def test_two_engines_run_two_jobs_at_once_each_job_on_one(two):
    c, fcs, all_ = two
    ids = [jobqueue.add(c, graph(s)) for s in range(1, 6)]
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    runs = jobqueue.running_jobs(c)
    assert [r["id"] for r in runs] == ids[:2] and {r["engine"] for r in runs} == {"gpu0", "gpu1"}  # the first two in line, one each
    assert jobqueue.running(c)["id"] == ids[0]  # asked for one: the one started first
    assert [len(fc.received) for fc in fcs] == [1, 1]
    jobqueue.tick(c, all_)  # busy engines are handed nothing more
    assert [len(fc.received) for fc in fcs] == [1, 1]
    wait_done(c, all_, 5)
    assert sorted(p for fc in fcs for p in fc.client_of) == sorted(ids)  # every job ran, once
    assert all(n >= 2 for n in (len(fc.received) for fc in fcs))  # and both engines worked


def test_a_card_root_stopped_gets_no_job_and_its_job_goes_back_first_in_line(two):
    """One card's engine stopped by root: the job it ran is first in line again, for the other card; the queue
    hands the stopped card nothing until it is started."""
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 30
    a, b, x = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2)), jobqueue.add(c, graph(3))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    assert {on(c, a), on(c, b)} == {"gpu0", "gpu1"}
    mine = a if on(c, a) == "gpu1" else b
    engines.set_stopped(c, "gpu1", True)
    assert jobqueue.release(c, "gpu1") == mine and engines.stopped(c) == {"gpu1"}
    row = lambda pid: c.execute("SELECT state, engine FROM queue WHERE id = ?", (pid,)).fetchone()[:]  # noqa: E731
    assert row(mine) == ("waiting", None)
    assert [r[0] for r in c.execute("SELECT id FROM queue WHERE state = 'waiting' ORDER BY position")] == [mine, x]  # first in line
    n = len(fcs[1].received)
    jobqueue.tick(c, all_)
    assert len(fcs[1].received) == n and row(mine)[0] == "waiting"  # the stopped card takes nothing
    engines.set_stopped(c, "gpu1", False)
    assert engines.stopped(c) == set()


def test_stop_puts_every_running_job_back_in_order_and_cancel_interrupts_on_its_engine(two):
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 5
    a, b, d = (jobqueue.add(c, graph(s)) for s in (1, 2, 3))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    assert {on(c, a), on(c, b)} == {"gpu0", "gpu1"}
    out = jobqueue.stop(c, all_)
    assert out["all"] == [a, b] and jobqueue.paused(c) and not jobqueue.running_jobs(c)
    assert jobqueue.waiting_ids(c) == [a, b, d]  # back first in line, as they were
    assert on(c, a) is None and on(c, b) is None  # for any engine
    jobqueue.set_paused(c, False, all_)
    second = next(r for r in jobqueue.running_jobs(c) if r["id"] == b)
    fc = fcs[int(second["engine"][-1])]
    started(fc, b)
    assert jobqueue.cancel(c, all_, [b, d]) == {"cancelled": 2}
    t0 = time.time()
    while b not in fc.interrupted:
        assert time.time() - t0 < 5, "the job's own engine was not asked to stop it"
        time.sleep(0.02)
    assert b not in fcs[1 - int(second["engine"][-1])].interrupted


def test_an_engine_that_goes_away_gives_its_job_back_and_the_other_keeps_working(two):
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 5
    a, b = (jobqueue.add(c, graph(s)) for s in (1, 2))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    lost = next(r for r in jobqueue.running_jobs(c) if r["engine"] == "gpu1")
    with fcs[1].lock:  # the engine restarted: it knows nothing of the job
        fcs[1].pending.clear()
    fcs[1].interrupted.add(lost["id"]); fcs[1].forget = True
    t0 = time.time()
    while fcs[1].running is not None:
        assert time.time() - t0 < 5
        time.sleep(0.02)
    fcs[1].history.pop(lost["id"], None)
    jobqueue.set_paused(c, True)  # (it would be handed over again at once)
    jobqueue.tick(c, all_)
    assert jobqueue.waiting_ids(c)[0] == lost["id"] and on(c, lost["id"]) is None  # back first in line, for any engine
    assert [r["engine"] for r in jobqueue.running_jobs(c)] == ["gpu0"]  # the other engine's job goes on


def test_an_engine_that_keeps_failing_for_its_own_reasons_is_set_aside(two):
    c, fcs, all_ = two
    bad = all_.all[1]
    for _ in range(engines.limits()[0]):
        assert not bad.aside
        bad.fault("Allocation on device failed: out of memory", alone=False)
    assert bad.aside and "memory" in bad.why
    from app.routes import engines as engines_route
    monkey = pytest.MonkeyPatch()
    monkey.setattr(engines, "machine", all_)
    try:
        shown = next(e for e in engines_route.get_engines() if e["id"] == bad.id)
    finally:
        monkey.undo()
    assert shown["state"] == "aside" and "memory" in shown["why"] and 0 < shown["again_in"] <= engines.limits()[1]  # why, and for how long
    ids = [jobqueue.add(c, graph(s)) for s in (1, 2)]
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    assert [r["engine"] for r in jobqueue.running_jobs(c)] == ["gpu0"] and len(fcs[1].received) == 0  # handed nothing meanwhile
    bad.aside_until = 0  # the pause is over: tried again
    jobqueue.tick(c, all_)
    assert on(c, ids[1]) == "gpu1"
    # what is the job's own failure never counts against an engine; the only engine of a machine is never set aside
    assert engines.its_own("CUDA out of memory") and not engines.its_own("Value not in list: ckpt_name") and not engines.its_own(None)
    only = engines.Engine("gpu0", bad.client)
    for _ in range(10):
        only.fault("out of memory", alone=True)
    assert not only.aside


def test_files_are_named_by_node_and_job_so_two_engines_never_choose_the_same_name(two, tmp_path):
    """The same template, twice, one on each engine, saving into one folder: two files, and each still says which
    node saved it (its collection and tags are read by that: arrival.sent_with)."""
    import re

    from app import arrival
    c, fcs, all_ = two
    a, b = (jobqueue.add(c, graph(s)) for s in (1, 2))
    names = []
    for pid in (a, b):
        g = jobqueue.graph_of(c, pid)
        names += [n["inputs"]["filename_prefix"] for n in g.values() if "filename_prefix" in n.get("inputs", {})]
    assert len(names) == 2 and names[0] != names[1] and all(re.fullmatch(r":root:/cs-\w+~[0-9a-f]{8}", n) for n in names)
    node = names[0].split("cs-")[1].split("~")[0]
    for name in (f"cs-{node}~{a[:8]}_00001_.png", f"cs-{node}_00001_.png", f"cs-my-node~{a[:8]}_00012_.png"):  # with a job, from before, a node with a dash
        from PIL import Image, PngImagePlugin
        info = PngImagePlugin.PngInfo()
        want = name.split("cs-")[1].split("~")[0].split("_0")[0]
        info.add_text("comfyshelf", '{"labels": {"%s": {"collection": "kept", "tags": []}}}' % want)
        Image.new("RGB", (8, 8)).save(tmp_path / name, pnginfo=info)
        assert arrival.sent_with(tmp_path / name) == {"collection": "kept", "tags": []}, name


def test_the_first_engines_client_stands_for_all_the_machines_engines(two, monkeypatch):
    """What ticks the queue with the app's client (a new task, a resume, the worker) feeds every engine, and never
    takes a job running on another engine for one the first engine lost."""
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 5
    monkeypatch.setattr(engines, "machine", all_)
    a, b = (jobqueue.add(c, graph(s)) for s in (1, 2))
    jobqueue.set_paused(c, False, all_.first.client)
    assert {on(c, a), on(c, b)} == {"gpu0", "gpu1"}
    for _ in range(3):
        jobqueue.tick(c, all_.first.client)
    assert [r["id"] for r in jobqueue.running_jobs(c)] == [a, b] and [len(fc.client_of) for fc in fcs] == [1, 1]  # still running, each sent once
    assert jobqueue.stop(c, all_.first.client)["all"] == [a, b]


def test_the_queue_lists_every_running_job_and_shares_the_waiting_ones_out_between_engines(two, monkeypatch):
    c, fcs, all_ = two
    all_.all[0].label, all_.all[1].label = "Arc Pro B70 (1)", "Arc Pro B70 (2)"
    monkeypatch.setattr(engines, "machine", all_)
    for fc in fcs:
        fc.run_seconds = 0.2
    jobqueue.set_paused(c, False)
    for s in (1, 2):
        jobqueue.add(c, graph(s))
    wait_done(c, all_, 2)  # two jobs done: what a job takes is known
    events.drain()
    for fc in fcs:
        fc.run_seconds = 5
    ids = [jobqueue.add(c, graph(s)) for s in range(3, 8)]
    jobqueue.tick(c, all_)
    snap = queue.snapshot(c)
    assert [j["id"] for j in snap["running"]] == ids[:2] and {j["card"] for j in snap["running"]} == {"Arc Pro B70 (1)", "Arc Pro B70 (2)"}
    assert [j["id"] for j in snap["pending"]] == ids[2:]
    a, b, d = (j["starts"] for j in snap["pending"])
    e = snap["pending"][0]["estimate"]
    assert abs(a - b) < e / 2 and d - a > e / 2  # the next two start together, one on each engine; the third after one of them
    assert snap["done_at"] - snap["now"] < 3.5 * e  # five jobs on two engines: three jobs' time, not five
    assert not any(j["overdue"] for j in snap["running"])
    # a job far past its estimate says so, and says no time left it cannot know (not "~0 s left" for hours)
    c.execute("UPDATE queue SET started_at = started_at - ? WHERE id = ?", (queue.OVERDUE_MIN_S + 10 * e, ids[0]))
    late = next(j for j in queue.snapshot(c)["running"] if j["id"] == ids[0])
    assert late["overdue"] and (late["left"] is None or late["progress"])
    jobqueue.stop(c, all_)


def test_the_app_has_an_engine_for_each_address_the_launcher_gives(monkeypatch):
    monkeypatch.delenv("ENGINE_URLS", raising=False)
    assert engines.urls("http://127.0.0.1:8188") == ["http://127.0.0.1:8188"]  # one: the address in the settings
    monkeypatch.setenv("ENGINE_URLS", "http://127.0.0.1:8288, http://127.0.0.1:8289")
    assert engines.urls("http://127.0.0.1:8188") == ["http://127.0.0.1:8288", "http://127.0.0.1:8289"]


def test_engines_take_the_jobs_they_have_the_model_for_and_the_queue_says_why(two, monkeypatch):
    """Two models, queued in turn: each engine keeps to one model instead of loading the other every time. A job
    taken ahead of others says why, and those it passed are counted."""
    c, fcs, all_ = two
    monkeypatch.setattr(engines, "machine", all_)
    for fc in fcs:
        fc.run_seconds = 0.15
    models = ["SDXL/a.safetensors", "SDXL/a.safetensors", "SDXL/b.safetensors", "SDXL/a.safetensors", "SDXL/b.safetensors", "SDXL/b.safetensors"]
    ids = [jobqueue.add(c, graph(s, model=m)) for s, m in enumerate(models, 1)]
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    first = {r["id"]: r for r in jobqueue.running_jobs(c)}
    assert set(first) == {ids[0], ids[2]}  # the second engine takes the other model, not the same one again
    assert first[ids[0]]["why"] is None and first[ids[2]]["why"] == "Model on no other card"
    assert c.execute("SELECT skips FROM queue WHERE id = ?", (ids[1],)).fetchone()[0] == 1  # passed over once
    snap = queue.snapshot(c)
    assert {j["id"]: j.get("why") for j in snap["running"]} == {ids[0]: None, ids[2]: "Model on no other card"}
    wait_done(c, all_, 6)
    by = {}
    for r in c.execute("SELECT id, engine FROM queue"):
        by.setdefault(r["engine"], set()).add(models[ids.index(r["id"])])
    assert sorted(map(sorted, by.values())) == [["SDXL/a.safetensors"], ["SDXL/b.safetensors"]]  # one model each, never reloaded
    # the rule turned off (a setting): the line's order
    from app import prefs
    prefs.put("comfy.cards.affinity", False)
    try:
        jobqueue.set_paused(c, True)
        more = [jobqueue.add(c, graph(s, model=m)) for s, m in enumerate(["SDXL/b.safetensors", "SDXL/b.safetensors", "SDXL/a.safetensors"], 10)]
        jobqueue.set_paused(c, False)
        jobqueue.tick(c, all_)
        assert {r["id"] for r in jobqueue.running_jobs(c)} == set(more[:2])
        jobqueue.stop(c, all_)
    finally:
        prefs.put("comfy.cards.affinity", True)


def test_run_on_keeps_a_job_for_one_engine(two, monkeypatch):
    c, fcs, all_ = two
    monkeypatch.setattr(engines, "machine", all_)
    for fc in fcs:
        fc.run_seconds = 5
    a, b, d = (jobqueue.add(c, graph(s)) for s in (1, 2, 3))
    assert jobqueue.pin(c, [a, b], "gpu1") == {"pinned": 2}
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    runs = {r["engine"]: r for r in jobqueue.running_jobs(c)}
    assert runs["gpu1"]["id"] == a and runs["gpu1"]["why"] == "Run on this card" and runs["gpu0"]["id"] == d  # gpu0 takes what it may
    assert jobqueue.waiting_ids(c) == [b]  # the other pinned job waits for its card, though gpu0 would be free sooner
    assert jobqueue.pin(c, [b], None) == {"pinned": 1} and jobqueue.pin(c, [a], "gpu0") == {"pinned": 0}  # any card again; a running job is where it is
    jobqueue.stop(c, all_)


GB = 2**30


def card(free, loaded=(), peak=None, total=32):
    """What an engine says it holds (engine/comfyshelf_live/state.py), in GB."""
    return {"card": {"kind": "xpu", "total": total * GB, "free": free * GB, "peak": peak * GB if peak else None, "card_wide": True},
            "loaded": [{"name": "SDXL", "size": s * GB, "on_card": s * GB} for s in loaded]}


def test_cards_are_chosen_by_the_room_they_have_now(two, monkeypatch):
    """Another program holds most of one card: the big job goes to the other card, the small one runs here meanwhile.
    What a job really took is learned when it ends, and a card that let its models go is known to hold nothing."""
    c, fcs, all_ = two
    monkeypatch.setattr(engines, "machine", all_)
    monkeypatch.setattr(jobqueue, "_ram_free", lambda: None)
    fcs[0].state, fcs[1].state = card(free=8), card(free=30)
    for fc in fcs:
        fc.run_seconds = 0.2
    big, small = "SDXL/big.safetensors", "SDXL/small.safetensors"
    c.execute("INSERT INTO needs (models, peak, at) VALUES (?,?,0), (?,?,0)", (big, 20 * GB, small, 6 * GB))
    c.commit()
    a, b = jobqueue.add(c, graph(1, model=big)), jobqueue.add(c, graph(2, model=small))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    runs = {r["engine"]: r for r in jobqueue.running_jobs(c)}
    assert runs["gpu0"]["id"] == b and runs["gpu0"]["why"] == "Fits this card" and runs["gpu1"]["id"] == a
    for fc in fcs:  # what each took at most, as the engine counted it
        fc.state = card(free=8 if fc is fcs[0] else 8, loaded=[5] if fc is fcs[0] else [22], peak=7 if fc is fcs[0] else 23)
    wait_done(c, all_, 2)
    # more than was thought: kept, for jobs of that size (what was known before sizes were kept stays, for the other sizes)
    assert dict(c.execute("SELECT models, peak FROM needs").fetchall()) == {big: 20 * GB, small: 6 * GB, big + "\n@0": 23 * GB, small + "\n@0": 7 * GB}
    assert all_.all[1].room == 30 * GB and all_.all[1].models == {big}  # what is free, and what it holds itself
    fcs[1].state = card(free=30)  # root freed its memory: it holds nothing now
    for e in all_:
        e.client._state = None  # (asked again now, not within the second an answer is kept)
    jobqueue.add(c, graph(3, model=small))
    jobqueue.tick(c, all_)
    assert all_.all[1].models in (frozenset(), {small})  # no longer thought to hold the big model
    jobqueue.stop(c, all_)


def test_a_job_out_of_memory_on_one_card_is_given_once_to_a_card_with_more_room(two, monkeypatch):
    c, fcs, all_ = two
    monkeypatch.setattr(engines, "machine", all_)
    monkeypatch.setattr(jobqueue, "_ram_free", lambda: None)
    fcs[0].state, fcs[1].state = card(free=30), card(free=10)  # the job goes to gpu1 only because gpu0 is set busy below
    fcs[1].fails = "Allocation on device failed: out of memory"
    for fc in fcs:
        fc.run_seconds = 0.2
    busy = jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    assert on(c, busy) == "gpu0"
    job = jobqueue.add(c, graph(2))
    jobqueue.tick(c, all_)
    assert on(c, job) == "gpu1"
    t0 = time.time()
    while c.execute("SELECT retried FROM queue WHERE id = ?", (job,)).fetchone()[0] == 0:
        assert time.time() - t0 < 5, "not given to the other card"
        jobqueue.tick(c, all_)
        time.sleep(0.02)
    r = c.execute("SELECT state, pin, error FROM queue WHERE id = ?", (job,)).fetchone()
    assert r["state"] in ("waiting", "running") and r["pin"] == "gpu0" and r["error"] is None  # not failed: waiting for the card with room
    wait_done(c, all_, 2)
    r = c.execute("SELECT state, engine, why FROM queue WHERE id = ?", (job,)).fetchone()
    assert (r["state"], r["engine"], r["why"]) == ("done", "gpu0", "Out of memory on another card")
    # a second time it fails for good: once is enough
    fcs[0].fails = fcs[1].fails
    fcs[0].state, fcs[1].state = card(free=10), card(free=30)
    again = jobqueue.add(c, graph(3))
    c.execute("UPDATE queue SET retried = 1 WHERE id = ?", (again,))
    c.commit()
    wait_done(c, all_, 3)
    assert c.execute("SELECT state FROM queue WHERE id = ?", (again,)).fetchone()[0] == "failed"


def test_a_card_is_named_as_its_engine_names_its_device(two):
    c, fcs, all_ = two
    fcs[0].devices = [{"name": "xpu:0 Intel(R) Arc(TM) Pro B70 Graphics", "type": "xpu", "vram_total": 32 * GB, "vram_free": 30 * GB}]
    fcs[1].devices = [{"name": "cuda:0 NVIDIA GeForce RTX 4070 : cudaMallocAsync", "type": "cuda"}]
    assert [engines.name(e, i) for i, e in enumerate(all_)] == ["Arc Pro B70 (1)", "RTX 4070 (2)"]
    fcs[0].devices = []
    assert engines.name(all_.all[0], 0) == "Arc Pro B70 (1)"  # asked once
    other = engines.Engine("gpu2", comfy.Client("http://127.0.0.1:9"))
    assert engines.name(other, 2) == "Card 3"  # not answering: numbered until it does


def test_different_cards_keep_their_own_durations(two, monkeypatch):
    """A fast card and a slow one: a running job's time left comes from its own kind of card."""
    c, fcs, all_ = two
    all_.all[0].label, all_.all[1].label = "Arc Pro B70 (1)", "RTX 4070 (2)"
    monkeypatch.setattr(engines, "machine", all_)
    assert engines.kind("gpu0") == "Arc Pro B70" and engines.mixed()
    g = graph(1)
    for i, (card_, secs) in enumerate([("Arc Pro B70", 10.0), ("Arc Pro B70", 10.0), ("RTX 4070", 4.0), ("RTX 4070", 4.0)]):
        queue._info.clear()
        queue.learn(c, f"d{i}", g, secs, card_)
    c.commit()
    key = queue._what(c, "d0", g)["key"]
    assert queue.Estimator(c).seconds(key) == 7.0  # everyone's: what a waiting job is told
    assert queue.Estimator(c, card="Arc Pro B70").seconds(key) == 10.0 and queue.Estimator(c, card="RTX 4070").seconds(key) == 4.0
    assert queue.Estimator(c, card="Another").seconds(key) == 7.0  # a kind with no job done yet: everyone's
    for fc in fcs:
        fc.run_seconds = 5
    a, b = (jobqueue.add(c, graph(s)) for s in (1, 2))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    est = {j["card"]: j["estimate"] for j in queue.snapshot(c)["running"]}
    assert est == {"Arc Pro B70 (1)": 10.0, "RTX 4070 (2)": 4.0}
    jobqueue.stop(c, all_)
    all_.all[1].label = "Arc Pro B70 (2)"
    assert not engines.mixed()  # two of a kind: one estimate serves both


def test_the_worker_wakes_for_a_new_job_and_the_caller_does_not_wait():
    """What queues a job asks the queue's worker for a round now (jobqueue.wake). The call returns at once."""
    from app import workers
    ran = []
    loop = workers.Loop("t", 30, lambda: ran.append(time.time()))  # its own time would be half a minute away
    loop.start()
    try:
        t0 = time.time()
        loop.wake()
        assert time.time() - t0 < 0.05
        while not ran:
            assert time.time() - t0 < 2, "the worker did not wake"
            time.sleep(0.01)
    finally:
        loop.stop()


def test_cancel_and_stop_from_a_request_do_not_wait_for_the_engine(env, monkeypatch):
    """The queue's own part is done when the request answers (the queue paused, the waiting jobs gone); an engine
    that takes its time to answer is told beside it."""
    c, fc, client = env
    fc.run_seconds = 5
    a, b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    jobqueue.set_paused(c, False, client)
    started(fc, a)
    real = client.interrupt

    def slow(pid):
        time.sleep(1.0)
        return real(pid)
    monkeypatch.setattr(client, "interrupt", slow)
    t0 = time.time()
    out = jobqueue.stop_soon(c, client)
    assert time.time() - t0 < 0.3 and out == {"stopped": a, "requeued": a, "all": [a]} and jobqueue.paused(c)
    t0 = time.time()
    while jobqueue.running(c):
        assert time.time() - t0 < 10, "the engine was not told"
        time.sleep(0.05)
    assert jobqueue.waiting_ids(c) == [a, b]  # back first in line, once the engine let go
    jobqueue.set_paused(c, False, client)
    started(fc, a)
    t0 = time.time()
    assert jobqueue.cancel(c, client, [a, b], wait=False) == {"cancelled": 2} and time.time() - t0 < 0.3
    assert jobqueue.waiting_ids(c) == []  # the waiting one is gone at once
    t0 = time.time()
    while a not in fc.interrupted:
        assert time.time() - t0 < 5, "the running job's engine was not told"
        time.sleep(0.05)


def test_the_engines_folders_are_written_directly_where_comfyshelf_has_them(tmp_path):
    """Docker: ComfyUI's input and user folders are ComfyShelf's too. A job's image and a saved workflow are file
    writes there, with no engine asked (this one answers nothing at all)."""
    root = tmp_path / "comfyui"
    for d in ("models", "input", "user"):
        (root / d).mkdir(parents=True)
    client = comfy.Client("http://127.0.0.1:9", models_dir=root / "models")  # nothing listens there
    assert client.upload(b"png-bytes", "shelf-abc.png") == "shelf-abc.png" and (root / "input" / "shelf-abc.png").read_bytes() == b"png-bytes"
    assert client.upload(b"new", "shelf-abc.png") == "shelf-abc.png" and (root / "input" / "shelf-abc.png").read_bytes() == b"new"  # replaced
    assert client.upload(b"other", "shelf-abc.png", overwrite=False) == "shelf-abc (1).png"  # kept apart, named as ComfyUI would
    assert client.upload(b"x", "../../escape.png") == "escape.png" and not (tmp_path / "escape.png").exists()  # only ever into the folder
    client.put_user_file("workflows/a/one.json", {"nodes": []})
    assert json.loads((root / "user" / "default" / "workflows" / "a" / "one.json").read_text()) == {"nodes": []}
    client.move_user_file("workflows/a/one.json", "workflows/b/two.json")
    assert (root / "user" / "default" / "workflows" / "b" / "two.json").is_file() and not (root / "user" / "default" / "workflows" / "a" / "one.json").exists()
    client.put_user_file("workflows/b/three.json", {})
    for bad in (lambda: client.move_user_file("workflows/b/two.json", "workflows/b/three.json"),  # never over another
                lambda: client.delete_user_file("workflows/none.json"), lambda: client.put_user_file("../../../out.json", {})):
        with pytest.raises(comfy.ComfyError):
            bad()
    client.delete_user_file("workflows/b/two.json")
    assert not (root / "user" / "default" / "workflows" / "b" / "two.json").exists()
    # a ComfyUI elsewhere (no folders here): sent to it, as before
    away = comfy.Client("http://127.0.0.1:9")
    with pytest.raises(comfy.ComfyError, match="not reachable"):
        away.upload(b"x", "a.png")


@pytest.fixture
def three(two, tmp_path, monkeypatch):
    """Two cards with an engine each, and one more engine that sees both (Speed)."""
    from app import prefs, speed
    c, fcs, all_ = two
    every = FakeComfy(tmp_path / "out-all", run_seconds=0.3)
    srv = every.serve()
    all_.shared = engines.Engine(engines.SHARED, comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}"), engines.EVERY)
    now = prefs.now()
    cards = now.comfy.cards.model_copy(update={"speed": True, "speed_after": 0})
    monkeypatch.setattr(prefs, "now", lambda: now.model_copy(update={"comfy": now.comfy.model_copy(update={"cards": cards})}))
    monkeypatch.setattr(speed, "_not_before", 0.0)
    yield c, fcs, every, all_
    srv.shutdown()


def test_a_job_alone_in_the_queue_is_given_every_card(three):
    """Speed: one job waiting and nothing running. The cards' engines free their memory, and the job goes to the
    engine that sees every card, with the split node before its sampler. Two jobs waiting: one for each card."""
    from app import dispatch, speed
    c, fcs, every, all_ = three
    g = graph(1)
    pid = jobqueue.add(c, g)
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    row = c.execute("SELECT state, engine, why FROM queue WHERE id = ?", (pid,)).fetchone()[:]
    assert row == ("running", engines.SHARED, dispatch.EVERY)
    assert [len(fc.received) for fc in fcs] == [0, 0] and all(getattr(fc, "freed", False) for fc in fcs)
    sent = every.received[-1]
    node = next(n for n in sent.values() if n["class_type"] == speed.NODE)
    sampler = next(n for n in sent.values() if n["class_type"] == "KSampler")
    assert node["inputs"]["max_gpus"] == 2 and sampler["inputs"]["model"][0].startswith(speed.PREFIX)
    assert speed.unsplit(sent) == json.loads(c.execute("SELECT graph FROM queue WHERE id = ?", (pid,)).fetchone()[0])  # without the node: the job's own workflow
    more = jobqueue.add(c, graph(2))  # queued meanwhile: it waits for the cards
    jobqueue.tick(c, all_)
    assert c.execute("SELECT state FROM queue WHERE id = ?", (more,)).fetchone()[0] == "waiting" and [len(fc.received) for fc in fcs] == [0, 0]
    wait_done(c, all_, 2)
    assert every.freed  # done: the cards are their own engines' again
    assert len(every.received) == 2 and sum(len(fc.received) for fc in fcs) == 0  # the second was alone in its turn: every card too
    # two waiting: a job for each card, none for every card
    a, b = jobqueue.add(c, graph(3)), jobqueue.add(c, graph(4))
    jobqueue.tick(c, all_)
    assert {on(c, a), on(c, b)} == {"gpu0", "gpu1"} and len(every.received) == 2
    wait_done(c, all_, 4)


def test_every_card_is_only_for_jobs_that_gain(three, monkeypatch):
    """CFG 1 gains nothing; a job kept for one card stays there; a short job is not worth freeing the cards for;
    Speed off: never. A job the engine for every card fails for its own reasons runs on one card instead."""
    from app import prefs, speed
    c, fcs, every, all_ = three
    jobqueue.set_paused(c, False)
    flat = graph(1)
    next(n for n in flat.values() if n["class_type"] == "KSampler")["inputs"]["cfg"] = 1
    assert speed.split(flat, 2) is None
    p1 = jobqueue.add(c, flat)
    jobqueue.tick(c, all_)
    assert on(c, p1) in ("gpu0", "gpu1")
    wait_done(c, all_, 1)
    p2 = jobqueue.add(c, graph(2))
    jobqueue.pin(c, [p2], "gpu1")
    jobqueue.tick(c, all_)
    assert on(c, p2) == "gpu1"
    wait_done(c, all_, 2)
    assert len(every.received) == 0
    # the engine for every card fails the job (out of memory): the job is first in line again and runs on one card
    every.fails = "Allocation on device failed: out of memory"
    p3 = jobqueue.add(c, graph(3))
    jobqueue.tick(c, all_)
    assert on(c, p3) == engines.SHARED
    wait_done(c, all_, 3)
    assert c.execute("SELECT state, engine FROM queue WHERE id = ?", (p3,)).fetchone()[:][0] == "done" and on(c, p3) in ("gpu0", "gpu1")
    assert len(every.received) == 1 and speed._not_before > time.time()  # left alone for a while
    monkeypatch.setattr(speed, "_not_before", 0.0)
    every.fails = ""
    now = prefs.now()
    off = now.comfy.cards.model_copy(update={"speed": False})
    monkeypatch.setattr(prefs, "now", lambda: now.model_copy(update={"comfy": now.comfy.model_copy(update={"cards": off})}))
    p4 = jobqueue.add(c, graph(4))
    jobqueue.tick(c, all_)
    assert on(c, p4) in ("gpu0", "gpu1") and len(every.received) == 1
    wait_done(c, all_, 4)


def test_an_image_made_on_every_card_is_described_as_one_card_makes_it():
    """The split node is not part of what the image is: taken out, the workflow and its signature are the job's."""
    from app import speed, workflow
    g = graph(9)
    both = speed.split(g, 2)
    assert both is not None and len(both) == len(g) + 1 and speed.unsplit(both) == g
    assert workflow.signature(speed.unsplit(both)) == workflow.signature(g) and speed.unsplit(g) is g


def test_jobs_too_big_for_every_card_fail_without_setting_the_cards_aside(two):
    """Twenty seeds of a workflow too big for any card: each job fails, and the cards stay in use. Jobs of different
    models failing one after the other still count against the card."""
    c, fcs, all_ = two
    eng = all_.all[0]
    for _ in range(10):
        eng.ran_short("big.safetensors", "out of memory", alone=False)
    assert not eng.aside
    for m in ("a", "b", "c"):
        eng.ran_short(m, "out of memory", alone=False)
    assert eng.aside


def test_a_job_kept_for_a_stopped_or_missing_card_is_taken_by_another(two):
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 30
    kept = jobqueue.add(c, graph(1))
    gone = jobqueue.add(c, graph(2))
    jobqueue.pin(c, [kept], "gpu1")
    c.execute("UPDATE queue SET pin = 'gpu7' WHERE id = ?", (gone,))  # a card the machine no longer has
    c.commit()
    engines.set_stopped(c, "gpu1", True)
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    assert on(c, kept) == "gpu0"  # its card is stopped: the free card takes it
    one = engines.Engines([all_.all[0]])
    c.execute("UPDATE queue SET state = 'cancelled' WHERE id = ?", (kept,))
    c.commit()
    fcs[0].run_seconds = 0.1
    wait_until = time.time() + 5
    while on(c, gone) is None and time.time() < wait_until:
        jobqueue.tick(c, one)
        time.sleep(0.05)
    assert on(c, gone) == "gpu0"


def test_choosing_other_cards_lets_go_of_what_was_kept_by_card(two):
    c, fcs, all_ = two
    engines.renumbered(c, "card1,card2")
    a = jobqueue.add(c, graph(1))
    jobqueue.pin(c, [a], "gpu1")
    engines.set_stopped(c, "gpu0", True)
    engines.renumbered(c, "card1,card2")  # the same cards: nothing changes
    assert c.execute("SELECT pin FROM queue WHERE id = ?", (a,)).fetchone()[0] == "gpu1" and engines.stopped(c) == {"gpu0"}
    engines.renumbered(c, "card2")  # gpu0 is another card now
    assert c.execute("SELECT pin FROM queue WHERE id = ?", (a,)).fetchone()[0] is None and engines.stopped(c) == set()


def test_a_users_job_at_the_top_goes_ahead_of_their_own_jobs_only(env):
    """The queue's order is root's: a user's "at the top" (and "after") puts a job ahead of that user's own waiting
    jobs, never ahead of anyone else's. Root's goes first in line."""
    from app import users
    c = env[0]
    root_first = jobqueue.add(c, graph(1))
    u, _ = users.create_user(c, "Pat")
    pat = users.Who(u, users.own_profile(c, u))
    t = users.who.set(pat)
    try:
        mine = jobqueue.add(c, graph(2))
        top = jobqueue.add(c, graph(3), front=True)
        not_mine = jobqueue.add(c, graph(4), after=root_first)
    finally:
        users.who.reset(t)
    first = jobqueue.add(c, graph(5), front=True)  # root's
    assert jobqueue.waiting_ids(c) == [first, root_first, top, mine, not_mine]


def test_an_engine_that_hangs_does_not_hold_up_the_other_card(two, monkeypatch):
    """One engine takes connections and never answers: once it has been found silent, a tick feeds the other card
    at once, and the silent one is asked beside the queue whether it is back."""
    c, fcs, all_ = two
    hung = all_.all[1]
    hung.client.timeout = 0.5
    monkeypatch.setattr(hung.client, "_req", lambda *a, **k: (time.sleep(0.5), (_ for _ in ()).throw(comfy.ComfyError("not reachable")))[1])
    hung.silent()
    ids = [jobqueue.add(c, graph(s)) for s in (1, 2, 3)]
    jobqueue.set_paused(c, False)
    t0 = time.time()
    jobqueue.tick(c, all_)
    assert time.time() - t0 < 0.4 and on(c, ids[0]) == "gpu0"
    time.sleep(0.05)
    assert hung.probing  # asked on a thread of its own


def test_a_job_that_starts_or_goes_back_in_line_says_which_card_it_had(env, monkeypatch):
    """The page moves its side panel and selection from a waiting job's card to the row of the image it is making,
    and back: the events say which card became which."""
    from app import events, placeholders, waiting
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    b = jobqueue.add(c, graph(1))
    c.commit()
    card = waiting.card_id(c, b)
    said = []
    monkeypatch.setattr(events, "emit", lambda name, profile=None, /, **d: said.append((name, d)))
    c.execute("UPDATE queue SET state = 'running', started_at = 5 WHERE id = ?", (b,))
    assert placeholders.sync(c)
    row = c.execute("SELECT id FROM images WHERE sha256 = ?", (placeholders.sha_of(b),)).fetchone()[0]
    assert said == [("image.queued", {"ids": [row], "was": [[card, row]]})]
    said.clear()
    c.execute("UPDATE queue SET state = 'waiting', started_at = NULL WHERE id = ?", (b,))
    assert placeholders.sync(c)
    assert said == [("image.gone", {"ids": [row], "how": "unqueued", "was": [[row, card]]})]


def test_a_job_the_engine_refuses_loses_what_it_was_given(env):
    """A job that fails before it runs never gets a row in the gallery: its stars must not stay behind."""
    from app import jobvalues, placeholders
    from app.attributes import storage
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    a = jobqueue.add(c, graph(1))
    assert jobvalues.give(c, a, 0, {"stars": 4})
    c.commit()
    jobqueue._finish(c, a, jobqueue.JOB.FAILED, "a node is missing")
    assert storage.image_values(c, "stars", 0, placeholders.sha_of(a)) is None


def test_the_cards_list_does_not_wait_on_a_slow_engine(two, monkeypatch):
    """The cards' list answers with what is known; the engines are asked beside it, for the next time."""
    from app.routes import engines as route
    c, fcs, all_ = two
    monkeypatch.setattr(engines, "machine", all_)
    slow = all_.all[1]
    monkeypatch.setattr(slow.client, "_req", lambda *a, **k: (time.sleep(0.5), {"card": {"free": 7, "total": 9}, "loaded": []})[1])
    t0 = time.time()
    first = route.get_engines()
    assert time.time() - t0 < 0.3 and first[1]["free"] is None
    deadline = time.time() + 3
    while slow.looking and time.time() < deadline:
        time.sleep(0.05)
    assert route.get_engines()[1]["free"] == 7


def test_waiting_jobs_queued_after_the_queue_was_emptied_are_not_taken_for_the_ones_before(env):
    """Row numbers start again from 1 once the queue table is empty: two jobs queued then have the numbers of the two
    before them. The waiting jobs' table must still be read again (waiting.py: its mark)."""
    from app import waiting
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    jobqueue.add(c, graph(11)), jobqueue.add(c, graph(12))
    assert {r["seed"] for r in c.execute(f"SELECT seed FROM {waiting.table(c)}")} == {11, 12}
    c.execute("DELETE FROM queue")
    c.commit()
    jobqueue.add(c, graph(21)), jobqueue.add(c, graph(22))
    assert {r["seed"] for r in c.execute(f"SELECT seed FROM {waiting.table(c)}")} == {21, 22}


def test_reading_a_few_jobs_reads_a_few_also_with_a_running_job_unread(env):
    """describe(c, n) reads about n jobs. With a running job not read yet its limit went below zero, which to SQLite
    is no limit: a request that looked at the queue read every job in line (a minute and more at 120,000 jobs)."""
    c, fc, client = env
    fc.run_seconds = 30
    for s in range(1, 201):
        jobqueue.add(c, graph(s))
    c.execute("DELETE FROM job_info")
    c.commit()
    queue._read_upto, queue._read_after = (), (None, None)
    jobqueue.set_paused(c, False)
    tick(c, client)  # one runs, unread
    c.execute("DELETE FROM job_info")
    c.commit()
    queue._read_upto = ()
    assert queue.describe(c, 10) <= 12
    assert c.execute("SELECT COUNT(*) FROM job_info").fetchone()[0] <= 12
    jobqueue.cancel(c, client, [r["id"] for r in jobqueue.running_jobs(c)])


def test_a_search_takes_the_parts_of_a_name():
    """"out/dre" finds "outdoors/dresses": each part anywhere in its part of the name, in order (matching.py)."""
    from app import matching
    hit = matching.matcher("out/dre")
    assert hit("outdoors/dresses") and hit("a red coat outdoors/summer/dresses") and not hit("dresses/outdoors")
    assert matching.matcher("Park OUT")("outdoors/park") and not matching.matcher("park beach")("outdoors/park")
    assert matching.like("Out/Dre") == "%out%/%dre%"


def test_sorted_by_prompt_the_collection_shown_then_the_prompt_itself():
    """The Prompt column shows a prompt's collection: sorted by it first, then by the prompt as the gallery sorts it
    (its text in natural order, then its hash), so one prompt's jobs stay together under a collection of several."""
    jobs = [{"id": 1, "prompt_alias": "outdoors/park", "positive": "a man running", "prompt_hash": "b1"},
            {"id": 2, "prompt_alias": "outdoors/park", "positive": "a dog sleeping", "prompt_hash": "a1"},
            {"id": 3, "prompt_alias": None, "positive": "zebra in a field", "prompt_hash": "c1"},
            {"id": 4, "prompt_alias": "outdoors/park", "positive": "a man running", "prompt_hash": "a2"},
            {"id": 5, "prompt_alias": "indoors", "positive": "a cat", "prompt_hash": "d1"},
            {"id": 6, "prompt_alias": "outdoors/park", "positive": "a dog sleeping", "prompt_hash": "a1"}]
    assert [j["id"] for j in sorted(jobs, key=queue.SORTS["prompt"])] == [5, 2, 6, 4, 1, 3]


def test_several_cards_monitors_are_one_background_worker():
    """With several cards, every engine's monitor is watched as one worker (app/background/monitor.py): it registers by
    name like any other, and its status is every monitor's at once. Without a name, the app did not start."""
    from app import comfy, engines, workers

    class M:
        def __init__(self, alive, error=None):
            self.s = {"alive": alive, "connected": alive, "error": error}

        def status(self):
            return self.s

    c = comfy.Client("http://127.0.0.1:1")
    m = engines.Monitors(engines.Engines([engines.Engine("gpu0", c, monitor=M(True)), engines.Engine("gpu1", c, monitor=M(False, "lost"))]))
    try:
        workers.register(m)
        assert workers._all["monitor"] is m
        assert m.status() == {"name": "monitor", "kind": "connection", "alive": False, "connected": False, "error": "lost"}
    finally:
        workers._all.pop("monitor", None)


def test_a_job_whose_image_came_in_before_its_first_tick_gets_no_queued_card(env):
    """A job of a second or two may be done, its file indexed, before a tick saw it run: its image is there, and a
    queued card beside it would wait half a minute for a file that already came."""
    from app import placeholders
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    pid = jobqueue.add(c, graph(5))
    c.execute("UPDATE queue SET state = 'running', started_at = 5 WHERE id = ?", (pid,))
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path, profile, job) VALUES ('sha-fast', 1, 1, '/x/cs-1_00001_.png', 0, ?)", (pid,))
    c.commit()
    assert placeholders.sync(c) is False and not c.execute("SELECT 1 FROM images WHERE sha256 = ?", (placeholders.sha_of(pid),)).fetchone()


def test_a_queued_card_goes_once_its_job_s_image_is_in(env):
    from app import placeholders
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    pid = jobqueue.add(c, graph(6))
    c.execute("UPDATE queue SET state = 'running', started_at = 5 WHERE id = ?", (pid,))
    assert placeholders.sync(c)
    c.execute("UPDATE queue SET state = 'done', finished_at = ? WHERE id = ?", (time.time(), pid))
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path, profile, job) VALUES ('sha-other', 1, 1, '/x/other.png', 0, ?)", (pid,))
    c.commit()
    assert placeholders.sync(c) and not c.execute("SELECT 1 FROM images WHERE sha256 = ?", (placeholders.sha_of(pid),)).fetchone()


def test_a_job_s_file_takes_its_own_queued_row_whatever_its_signature(env):
    from app import placeholders
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    pid = jobqueue.add(c, graph(7))
    c.execute("UPDATE queue SET state = 'running', started_at = 5 WHERE id = ?", (pid,))
    placeholders.sync(c)
    row = c.execute("SELECT id FROM images WHERE sha256 = ?", (placeholders.sha_of(pid),)).fetchone()
    assert placeholders.arrived(c, "a-signature-it-was-not-sent-with", 0, {"sha256": "sha-7", "missing": 0, "path": "/x/a.png", "job": pid}) == row["id"]


def test_the_finished_list_is_cleared_and_the_jobs_stay(env):
    """Clear empties the Finished list from now on; the jobs keep what they were (their images name them)."""
    from app import queue
    c, fc, client = env
    jobqueue.set_paused(c, True, client)
    old, mine = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    c.execute("UPDATE queue SET state = 'done', started_at = 1, finished_at = ? WHERE id = ?", (time.time() - 10, old))
    c.commit()
    assert [f["id"] for f in queue.finished(c)] == [old]
    queue.clear_finished(c)
    assert queue.finished(c) == [] and c.execute("SELECT 1 FROM queue WHERE id = ?", (old,)).fetchone()
    c.execute("UPDATE queue SET state = 'done', started_at = 1, finished_at = ? WHERE id = ?", (time.time() + 1, mine))
    c.commit()
    assert [f["id"] for f in queue.finished(c)] == [mine]  # what ends after is listed
    queue.clear_finished(c, mine=5)  # a user's own space: the whole list is not theirs to clear
    assert [f["id"] for f in queue.finished(c)] == [mine]


def test_a_jobs_pictures_go_to_the_engine_when_it_is_handed_over(tmp_path, monkeypatch):
    """Queueing is a put: a job keeps the pictures it needs, and the queue's worker puts them in the engine's input
    folder as it hands the job over. One already there is not sent again; one gone from the library fails the job."""
    from app import comfy, engine_files
    monkeypatch.setattr(engine_files, "record", lambda *a, **k: None)
    sent: list[str] = []

    class Engine:
        def _own(self, folder):
            return tmp_path / "input"

        def upload_image(self, path, name):
            (tmp_path / "input" / name).write_bytes(path.read_bytes())
            sent.append(name)
            return name
    (tmp_path / "input").mkdir()
    pic = tmp_path / "a.png"
    pic.write_bytes(b"png")
    job = {"inputs": json.dumps([[str(pic), "shelf-aaaa.png"]]), "profile": 0}
    class Db:  # what is written of it is engine_files' (stood in for above)
        def commit(self):
            pass
    jobqueue.hand_in(Db(), job, Engine())
    jobqueue.hand_in(Db(), job, Engine())  # there already: not again
    assert sent == ["shelf-aaaa.png"]
    gone = {"inputs": json.dumps([[str(tmp_path / "gone.png"), "shelf-bbbb.png"]]), "profile": 0}
    with pytest.raises(comfy.ComfyError, match="gone.png is gone from the library"):
        jobqueue.hand_in(Db(), gone, Engine())
    jobqueue.hand_in(Db(), {"inputs": None, "profile": 0}, Engine())  # a job with none: nothing to do


def test_side_engines_take_their_lanes_jobs_and_the_cards_never_wait_behind_them(two, monkeypatch, tmp_path):
    """Counts alone (the side lane) goes to the side engines while one runs, and only there; with none running, the
    cards take those jobs as any other, so nothing waits for an engine that is off."""
    import time as _time

    from app import side
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 30
    fs = FakeComfy(tmp_path / "side", run_seconds=0.2)
    srv = fs.serve()
    try:
        eng = engines.Engine("side-1-1", comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}"), engines.side_label("side-1-1"))
        all_.side.append(eng)
        monkeypatch.setattr(side, "per_card", lambda: 1)
        quick = [jobqueue.add(c, graph(s), lane=side.LANE) for s in (1, 2, 3)]  # first in line
        slow = [jobqueue.add(c, graph(s)) for s in (4, 5)]
        eng.answered()
        jobqueue.set_paused(c, False)
        jobqueue.tick(c, all_)
        assert {on(c, slow[0]), on(c, slow[1])} == {"gpu0", "gpu1"}  # the cards passed over the side lane's jobs
        assert on(c, quick[0]) == "side-1-1" and len(fs.received) == 1
        deadline = _time.time() + 10
        while jobqueue.waiting_ids(c) and _time.time() < deadline:  # the side engine works through its lane, beside the cards
            jobqueue.tick(c, all_)
            _time.sleep(0.05)
        assert sorted(fs.client_of) == sorted(quick) and all(p not in fs.client_of for p in slow)
        assert eng.label == "Side 1 of card 1"
        # the side engine off (not answering): the cards take that lane's jobs as any other
        assert jobqueue._lanes(None, all_) == " AND (lane IS NULL OR lane != 'side')"
        eng.silent_since, eng.heard = _time.time() - 60, 0.0
        assert jobqueue._lanes(None, all_) == ""
    finally:
        srv.shutdown()


def test_a_card_kept_for_inspect_takes_only_inspect_jobs_while_they_wait_then_any_job(two, monkeypatch):
    """Root keeps card 2 for Inspect: while Inspect jobs wait, that card takes only them and the other card none of
    them; when none waits, card 2 takes any job again."""
    from app import side
    c, fcs, all_ = two
    fcs[0].run_seconds, fcs[1].run_seconds = 30, 0.2
    monkeypatch.setattr(side, "reserved", lambda: 2)
    gen = [jobqueue.add(c, graph(s)) for s in (1, 2)]  # first in line
    insp = [jobqueue.add(c, graph(s), lane=side.INSPECT) for s in (3, 4)] + [jobqueue.add(c, graph(5), lane=side.LANE)]
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    assert on(c, gen[0]) == "gpu0" and on(c, insp[0]) == "gpu1"  # card 2 passed over the generation jobs ahead
    import time as _time
    deadline = _time.time() + 10
    while any(on(c, p) is None or c.execute("SELECT state FROM queue WHERE id = ?", (p,)).fetchone()[0] != "done" for p in insp) and _time.time() < deadline:
        jobqueue.tick(c, all_)
        _time.sleep(0.05)
    assert {on(c, p) for p in insp} == {"gpu1"}  # every Inspect job on the card kept for it
    jobqueue.tick(c, all_)
    assert on(c, gen[1]) == "gpu1"  # none waits: the card takes any job again


def test_the_engines_are_handed_their_jobs_at_the_same_time(two, monkeypatch):
    """Each engine's hand-over (its pictures sent, the job sent) runs beside the others': two slow ones take the time
    of one, not of both."""
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 5
    slow = 0.8
    for e in all_:
        real = e.client.queue_prompt
        monkeypatch.setattr(e.client, "queue_prompt", lambda *a, real=real, **k: (time.sleep(slow), real(*a, **k))[1])
    ids = [jobqueue.add(c, graph(s)) for s in (1, 2, 3)]
    jobqueue.set_paused(c, False)
    t0 = time.time()
    jobqueue.tick(c, all_)
    took = time.time() - t0
    runs = jobqueue.running_jobs(c)
    assert [r["id"] for r in runs] == ids[:2] and {r["engine"] for r in runs} == {"gpu0", "gpu1"}
    assert took < 1.6 * slow, took
    jobqueue.stop(c, all_)


def test_a_job_that_ends_wakes_the_queue(monkeypatch):
    """An engine says a job ended: the queue is asked for its next round then, not at its next half second."""
    from app import monitor
    woke = []
    monkeypatch.setattr(monitor, "ended", lambda: woke.append(1))
    monkeypatch.setattr(monitor, "ENDED_AFTER", 0.01)
    m = monitor.Monitor("http://127.0.0.1:1", "test")
    m._run_event("execution_start", {"prompt_id": "p"})
    m._run_event("executing", {"prompt_id": "p", "node": "3"})
    assert not woke
    m._run_event("execution_success", {"prompt_id": "p"})
    m._run_event("executing", {"prompt_id": "p", "node": None})  # ComfyUI says it twice: one wake
    time.sleep(0.1)
    assert woke == [1]


def test_auto_runs_as_many_side_engines_as_the_card_and_the_machine_have_room_for(two, monkeypatch):
    """Auto: none while the side lane has no jobs. With some, on the card kept for Inspect only: a few at first, then
    more as long as the card and the machine have room, by what the last ones were measured to take. All stopped a
    while after the lane's last job."""
    from app import side
    c, _fcs, all_ = two
    GIB = side.GIB
    monkeypatch.setattr(side, "auto", {})
    monkeypatch.setattr(side, "_looked", 0.0)
    monkeypatch.setattr(side, "_busy_at", 0.0)
    monkeypatch.setattr(side, "reserved", lambda: 2)
    sides = [engines.Engine(f"side-{k}-{n}", None) for n in range(1, 17) for k in (1, 2)]
    machine = engines.Engines(all_.all, None, sides)
    card1, card2 = all_.all
    card1.free, card2.free, card1.peak = 20 * GIB, 28 * GIB, 8 * GIB
    t = 1000.0
    assert side.plan(c, machine, now=t, mem=40 * GIB, cpus=32) == {1: 0, 2: 0}  # the lane has no jobs: none
    jobqueue.add(c, graph(1), lane=side.LANE)
    t += side.EVERY
    assert side.plan(c, machine, now=t, mem=40 * GIB, cpus=32) == {1: 0, 2: 4}  # a few, on the card kept for Inspect
    t += 1
    assert side.plan(c, machine, now=t, mem=40 * GIB, cpus=32) == {1: 0, 2: 4}  # within a few seconds: as it was
    card2.free = 22 * GIB  # the four took 6 GB of the card, and 4 GB of the machine
    t += side.SETTLE
    assert side.plan(c, machine, now=t, mem=36 * GIB, cpus=32)[2] == 4  # none of them has finished a job yet: not measured
    for n in range(1, 5):  # each of the four finished one: what they take now is what they take working
        c.execute("INSERT INTO queue (id, position, state, graph, engine, finished_at) VALUES (?, 0, 'done', '{}', ?, ?)", (f"w{n}", f"side-2-{n}", t))
    c.commit()
    t += side.EVERY
    assert side.plan(c, machine, now=t, mem=36 * GIB, cpus=32)[2] == 8
    assert (side.auto[2]["vram"], side.auto[2]["ram"]) == (int(1.5 * GIB), 1 * GIB)  # what one takes, measured
    card2.free = 16 * GIB  # four more, as measured
    t += side.SETTLE_MAX
    assert side.plan(c, machine, now=t, mem=32 * GIB, cpus=32)[2] == 12
    card2.free = 10 * GIB
    t += side.SETTLE_MAX
    assert side.plan(c, machine, now=t, mem=28 * GIB, cpus=32)[2] == 16  # (10 - 2) / 1.5: room for five more, sixteen at most
    card2.free = 1 * GIB  # under the margin (another program took some of the card meanwhile): one fewer
    t += side.SETTLE_MAX
    assert side.plan(c, machine, now=t, mem=24 * GIB, cpus=32)[2] == 15
    t += side.EVERY  # the machine short of memory: fewer at once, whatever is settling
    assert side.plan(c, machine, now=t, mem=5 * GIB, cpus=32)[2] == 12  # 3 GB under the margin, at 1 GB each
    assert side.on(machine) and all(engines.side_of(e.id)[0] == 2 for e in side.on(machine))
    c.execute("UPDATE queue SET state = 'done'")
    c.commit()
    t += side.IDLE + 1
    assert side.plan(c, machine, now=t, mem=24 * GIB, cpus=32) == {1: 0, 2: 0}  # no jobs for a while: all stopped
    monkeypatch.setattr(side, "per_card", lambda: None)
    assert side.wanted(machine) == {1: 0, 2: 0}
    # at most one per processor thread, less two: Counts runs on the processor, one thread in each
    jobqueue.add(c, graph(9), lane=side.LANE)
    card2.free = 28 * GIB
    for _ in range(4):
        t += side.SETTLE_MAX
        side.plan(c, machine, now=t, mem=60 * GIB, cpus=8)
    assert side.auto[2]["n"] == 6


def test_a_round_left_with_a_write_open_does_not_lock_out_the_hand_overs(two):
    """The hand-overs write on connections of their own. Whatever the round wrote is committed before them, so they
    never wait for it (they waited 30 seconds, and every request with them, then failed: database is locked)."""
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 5
    ids = [jobqueue.add(c, graph(s)) for s in (1, 2)]
    jobqueue.set_paused(c, False)
    c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('test.open', '1')")  # a write this round left open
    assert c.in_transaction
    t0 = time.time()
    jobqueue.tick(c, all_)
    assert time.time() - t0 < 5
    assert {r["id"] for r in jobqueue.running_jobs(c)} == set(ids)
    jobqueue.stop(c, all_)


def test_a_job_on_a_side_engine_no_longer_meant_to_run_goes_back_in_line(two, monkeypatch, tmp_path):
    """Fewer side engines wanted (Auto, short of memory): one that is stopped is never asked again, so the job it was
    running goes back in line, rather than being listed as running for good."""
    from app import side
    c, _fcs, all_ = two
    fs = FakeComfy(tmp_path / "side", run_seconds=30)
    srv = fs.serve()
    try:
        eng = engines.Engine("side-1-1", comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}"), engines.side_label("side-1-1"))
        all_.side.append(eng)
        monkeypatch.setattr(side, "per_card", lambda: 1)
        monkeypatch.setattr(side, "keep", lambda c, all_: None)
        job = jobqueue.add(c, graph(1), lane=side.LANE)
        eng.answered()
        jobqueue.set_paused(c, False)
        jobqueue.tick(c, all_)
        assert on(c, job) == "side-1-1"
        monkeypatch.setattr(side, "per_card", lambda: 0)  # stopped
        jobqueue.tick(c, all_)
        state, engine = c.execute("SELECT state, engine FROM queue WHERE id = ?", (job,)).fetchone()
        assert (state, engine) in (("waiting", None), ("running", "gpu0"), ("running", "gpu1"))  # back in line, or taken by a card
    finally:
        jobqueue.stop(c, all_)
        srv.shutdown()


def test_a_job_that_needs_an_archived_model_waits_for_it_to_be_restored(env, monkeypatch):
    """A model the engine does not have, but the archive does: asked back, the job held meanwhile (no engine takes
    it, its line says why); once restored, it runs. A restore that fails lets it go (the engine says what is missing)."""
    from app import archive
    c, fc, client = env
    monkeypatch.setenv("MODELS2_ID", "x")
    monkeypatch.setenv("MODELS2_ROLE", "archive")
    monkeypatch.setattr(archive, "_held", {})
    rel = "diffusion_models/Wan/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"
    c.execute("INSERT INTO model_archive (rel, size, archived_at) VALUES (?, 1, 0)", (rel,))
    g = graph(7)
    g["90"] = {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "weight_dtype": "default"}}
    pid = jobqueue.add(c, g)
    plain = jobqueue.add(c, graph(8))  # behind it
    jobqueue.set_paused(c, False)
    tick(c, client)
    moves = archive.state(c)["moves"]
    assert [(m["rel"], m["action"], m["why"]) for m in moves] == [(rel, "restore", "job")]
    row = c.execute("SELECT state, engine, why FROM queue WHERE id = ?", (pid,)).fetchone()
    assert row["state"] == "waiting" and row["engine"] is None
    assert row["why"] == "Waiting for wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors to be restored from the archive."
    wait_done(c, client, 1)
    assert c.execute("SELECT state FROM queue WHERE id = ?", (plain,)).fetchone()[0] == "done"  # the job behind it was not held up
    assert c.execute("SELECT state FROM queue WHERE id = ?", (pid,)).fetchone()[0] == "waiting"
    c.execute("UPDATE model_moves SET error = 'The archive no longer has this file.'")  # the restore failed
    c.commit()
    assert archive.holding(c) == set()


def test_the_whole_queue_s_sums_are_the_same_read_from_what_was_kept_of_each_job(env):
    """Root's time left and duplicates are summed over job_info alone (queue._whole): the same numbers as summed over
    the queue's own rows, with jobs waiting, running, ended, trimmed away, not read yet, and images already made."""
    import random
    from collections import Counter
    c, fc, client = env
    rnd = random.Random(7)
    kinds = [graph(s, steps=st, size=sz) for s in range(12) for st in (20, 30) for sz in (512, 1024)][:30]
    ids = [jobqueue.add(c, rnd.choice(kinds)) for _ in range(160)]
    for g in rnd.sample(kinds, 8):
        c.execute("INSERT INTO images (path, sha256, size, mtime_ns, gen_sig) VALUES (?, ?, 1, 1, ?)", (f"{id(g)}.png", str(id(g)), queue.workflow.signature(g)))
    c.commit()

    def same():
        groups, dups = queue._whole(c, 0)
        slow = c.execute("""SELECT j.k_model, j.k_w, j.k_h, j.k_steps, COUNT(*) FROM queue q LEFT JOIN job_info j ON j.id = q.id
                            WHERE q.state = 'waiting' GROUP BY 1, 2, 3, 4""").fetchall()
        assert Counter({tuple(r)[:4]: r[4] for r in slow}) == Counter({g[:4]: g[4] for g in groups if g[4]})
        assert dups == queue._dups(c, None, 0) and dups[1] > dups[0] > 0  # repeats, and first ones whose image is made

    queue.describe(c, None, ids[:100])  # the last 60 are not read yet
    same()
    queue.describe(c, None, ids)
    same()
    for i, pid in enumerate(rnd.sample(ids, 40)):  # some run, some ended
        c.execute("UPDATE queue SET state = ?, finished_at = ? WHERE id = ?", (("running", "done", "cancelled", "failed")[i % 4], time.time() + i, pid))
    c.commit()
    same()
    c.execute("UPDATE queue SET state = 'cancelled', finished_at = 1 WHERE id IN (SELECT id FROM queue WHERE state = 'waiting' LIMIT 20)")
    jobqueue.KEEP_FINISHED, kept = 5, jobqueue.KEEP_FINISHED
    try:
        jobqueue._trim(c)  # the oldest ended jobs leave the queue: what was kept of them leaves with them
        c.commit()
    finally:
        jobqueue.KEEP_FINISHED = kept
    assert not c.execute("SELECT COUNT(*) FROM job_info WHERE id NOT IN (SELECT id FROM queue)").fetchone()[0]
    same()
    s = queue.snapshot(c)
    assert (s["repeats"], s["dups"]) == queue._dups(c, None, 0) and s["total"] == c.execute("SELECT COUNT(*) FROM queue WHERE state = 'waiting'").fetchone()[0]


def test_the_memory_an_engine_held_before_it_was_stopped_under_a_job_is_learned(env):
    """An engine killed for memory never says what its job took: what its process held while running, as last seen,
    is kept for the job's models, so the job is not run beside another again without room for it."""
    c, fc, client = env
    fc.run_seconds = 30
    fc.state = {"card": {"free": 20 * 2**30, "total": 32 * 2**30, "peak": 0}, "loaded": [], "ram": 9 * 2**30}
    a = jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    tick(c, client)
    started(fc, a)
    for held in (30, 44, 41):  # as it grows, looked at while the job runs (asked at most once a second: fresh each time here)
        fc.state = {**fc.state, "ram": held * 2**30}
        client._state = None
        tick(c, client)
    with fc.lock:  # killed: the engine restarts and knows nothing of the job
        fc.interrupted.add(a)
    t0 = time.time()
    while fc.running:
        assert time.time() - t0 < 5; time.sleep(0.02)
    with fc.lock:
        fc.history.clear()
    fc.state = {**fc.state, "ram": 2 * 2**30}
    client._state = None
    tick(c, client)
    assert jobqueue._ram(c, a) == 44 * 2**30  # the most seen
    assert jobqueue._need(c, a, None) is None or jobqueue._need(c, a, None) > 0  # and the card's memory is not taken for known (nothing was seen of it)


def test_a_paused_queue_still_runs_what_someone_waits_for_at_a_window(env):
    """A prompt rewritten in New task is a few seconds of work its window waits for: held back by the pause, the window
    waited for as long as the queue was paused. The jobs that make images stay in line."""
    c, fc, client = env
    fc.run_seconds = 0.05
    a = jobqueue.add(c, graph(1))
    text = jobqueue.add(c, graph(2), front=True, source=jobqueue.TEXT_ONLY)
    assert jobqueue.paused(c)
    tick(c, client)
    started(fc, text)
    wait_done(c, client, 1)
    assert c.execute("SELECT state FROM queue WHERE id = ?", (text,)).fetchone()[0] == "done"
    tick(c, client)
    assert c.execute("SELECT state FROM queue WHERE id = ?", (a,)).fetchone()[0] == "waiting" and not fc.running  # the image's job: not while paused


def test_a_job_run_again_says_so_while_it_runs(env):
    """A job whose engine stopped under it goes back and runs again: silently, it looked as if nothing had happened."""
    c, fc, client = env
    fc.run_seconds = 30
    a = jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    tick(c, client)
    started(fc, a)
    assert queue.snapshot(c)["running"][0].get("tries") is None
    with fc.lock:
        fc.interrupted.add(a)
    t0 = time.time()
    while fc.running:
        assert time.time() - t0 < 5; time.sleep(0.02)
    with fc.lock:
        fc.history.clear()  # the engine restarted: it knows nothing of the job
    tick(c, client)
    tick(c, client)
    started(fc, a)
    assert queue.snapshot(c)["running"][0]["tries"] == 2


def test_the_database_sorts_groups_and_searches_as_the_rules_say(env):
    """Every sort, grouping and search of the Queue's list, worked out by the database (jobdims.py's columns), gives
    what SORTS, GROUPS and found say of each job, names given by the user (aliases) included."""
    import random
    c, fc, client = env
    rnd = random.Random(7)
    models = ["SDXL/zeta.safetensors", "SDXL/Alpha.safetensors", "SDXL/mid.safetensors"]
    for _ in range(60):
        jobqueue.add(c, graph(rnd.randint(1, 10**6), model=rnd.choice(models), steps=rnd.choice((8, 20, 30)), size=rnd.choice((512, 768, 1024)),
                              prompt=rnd.choice(("a cat 10", "a cat 9", "Zebra", "apple pie", "outdoors/dresses red"))))
    db.set_alias(c, "model", "zeta", "aardvark")  # a name sorts, groups and is found as the name
    from app.attributes import storage
    cats = {j["prompt_hash"] for j in queue.snapshot(c, limit=1000)["pending"] if j["positive"] == "a cat 9"}
    storage.put(c, "collection", 0, "prompt", list(cats), ["pets/cats"])  # a collection: found by the parts of its name, however short
    every = queue.snapshot(c, limit=1000)["pending"]
    assert len(every) == 60 and len({j["model"] for j in every}) == 3 and "aardvark" in {j["model"] for j in every}
    assert {j["prompt_alias"] for j in every} == {None, "pets/cats"}

    def ids(**kw):
        return [j["id"] for j in queue.snapshot(c, limit=1000, **kw)["pending"]]

    for key, rule in queue.SORTS.items():
        for desc in (False, True):
            want = [j["id"] for j in sorted(every, key=rule, reverse=desc)]
            assert ids(sort=key, desc=desc) == want, (key, desc)
            assert [j["id"] for j in queue.snapshot(c, sort=key, desc=desc, offset=20, limit=7)["pending"]] == want[20:27]
    for q in ("aardvark", "ZETA", "cat 9", "out/dre", "zebra 20", "nothing-has-this", "#" + (every[0]["prompt_hash"] or "x"), "ze", "pi a", 'a"b', "100%",
              "20", "8 cat", "30 zebra 7", "51", "512", str(every[5]["seed"]), "99", "p/c", "pe/ca cat", "x/", "aa", "al", "ze mi", "#" + every[0]["prompt_hash"][:2],
              "sd", "eu 20", "76", "×7"):
        want = [j["id"] for j in every if queue.found(q, j) or q == "ZETA" and j["model"] == "aardvark"]  # a file is found by its own name too
        got = queue.snapshot(c, q=q, limit=1000)
        assert [j["id"] for j in got["pending"]] == want and got["shown"] == len(want) and got["total"] == 60, q
        assert got["short"] == queue.short_words(q), q
        assert len(want) > 0 or q not in ("p/c", "pe/ca cat", "al", "20", "8 cat", "aa", "#" + every[0]["prompt_hash"][:2]), q
    for key, rule in queue.GROUPS.items():
        for sort in ("", "seed", "model"):
            listed = sorted(every, key=queue.SORTS[sort]) if sort else every
            first = {}
            for i, j in enumerate(listed):
                first.setdefault(rule(j), i)
            want = sorted(listed, key=lambda j: first[rule(j)])
            got = queue.snapshot(c, group=key, sort=sort, limit=1000)
            assert [j["id"] for j in got["pending"]] == [j["id"] for j in want], (key, sort)
            assert [(g["key"], g["count"]) for g in got["groups"]] == [(k, sum(rule(j) == k for j in every)) for k in first], (key, sort)
            assert [j["group"] for j in got["pending"]] == [rule(j) for j in want]
            one = next(iter(first))
            assert queue.snapshot(c, group=key, sort=sort, ids_of=one) == [j["id"] for j in want if rule(j) == one]
    for key in queue.GROUPS:  # groups that tie on the sort: the one whose first such job is ahead in the queue, either way
        for desc in (False, True):
            listed = sorted(every, key=queue.SORTS["steps"], reverse=desc)
            first = {}
            for i, j in enumerate(listed):
                first.setdefault(queue.GROUPS[key](j), i)
            got = queue.snapshot(c, group=key, sort="steps", desc=desc, limit=1000)
            assert [g["key"] for g in got["groups"]] == list(first) and [j["id"] for j in got["pending"]] == [j["id"] for j in sorted(listed, key=lambda j: first[queue.GROUPS[key](j)])]
    assert queue.snapshot(c, sort="model", q="cat", ids_of="") == [j["id"] for j in sorted(every, key=queue.SORTS["model"]) if queue.found("cat", j)]
    # the text index follows the jobs: one that leaves the line is no longer found, one queued is
    monkey = jobqueue.add(c, graph(5, prompt="a capuchin monkey"))
    assert [j["id"] for j in queue.snapshot(c, q="puchin")["pending"]] == [monkey]
    c.execute("DELETE FROM job_info WHERE id = ?", (monkey,))
    c.execute("DELETE FROM queue WHERE id = ?", (monkey,))
    assert c.execute("SELECT COUNT(*) FROM job_text WHERE job_text MATCH '\"capuchin\"'").fetchone()[0] == 0 and not queue.snapshot(c, q="puchin")["pending"]
    few_was = queue.FEW_FOUND
    queue.FEW_FOUND = 0  # many found: the sorted list is walked for them, to the same answer
    try:
        assert queue.snapshot(c, sort="model", q="cat", ids_of="") == [j["id"] for j in sorted(every, key=queue.SORTS["model"]) if queue.found("cat", j)]
        got = queue.snapshot(c, group="model", sort="seed", q="cat", limit=1000)
    finally:
        queue.FEW_FOUND = few_was
    few = queue.snapshot(c, group="model", sort="seed", q="cat", limit=1000)
    assert [j["id"] for j in got["pending"]] == [j["id"] for j in few["pending"]] and got["pending"] and (got["groups"], got["shown"]) == (few["groups"], few["shown"])
    # a job's place in the queue and when it starts: the same however the list is sorted, and as the queue moves
    c.executemany("INSERT INTO durations (prompt_id, model, width, height, steps, seconds, finished) VALUES (?, ?, ?, ?, ?, ?, 1)",  # each job's time is known
                  [(f"{m}{sz}{st}", m, sz, sz, st, sz * st / 1000) for (m,) in c.execute("SELECT DISTINCT k_model FROM job_info").fetchall()
                   for sz in (512, 768, 1024) for st in (8, 20, 30)])

    def places(**kw):
        return {j["id"]: (j["pos"], j["starts"]) for j in queue.snapshot(c, limit=1000, **kw)["pending"]}

    def same(a, b):
        return a.keys() == b.keys() and all(a[k][0] == b[k][0] and a[k][1] == pytest.approx(b[k][1], abs=2) for k in a)
    plain = places()
    assert all(v[1] for v in plain.values()) and len({round(v[1]) for v in plain.values()}) > 50
    assert same(places(sort="seed"), plain) and same(places(group="model", sort="prompt", desc=True), plain)
    jobqueue.move(c, [every[40]["id"], every[41]["id"]], "top")
    jobqueue.cancel(c, client, [every[3]["id"]])
    now = places()
    assert len(now) == 59 and now[every[40]["id"]][0] == 1 and same(places(sort="seed"), now)
    assert same(places(q="cat", sort="model"), {k: v for k, v in now.items() if k in places(q="cat")})


def test_each_job_says_what_it_does_and_the_list_groups_sorts_and_searches_by_it(env):
    """The Queue names what each job does (Extend, Redraw, Enhance · Face...), without opening the job."""
    c, fc, client = env
    a = jobqueue.add(c, graph(1), task="Redraw")
    b = jobqueue.add(c, graph(2), task="Extend")
    d = jobqueue.add(c, graph(3), source="import")  # none said: where it came from
    e = jobqueue.add(c, graph(4))  # nothing says what: the old way a job was queued
    c.execute("INSERT INTO submissions (prompt_id, gen_sig, created, kind, what) VALUES (?, 's', 0, 'enhance', 'Face')", (e,))
    c.commit()
    jobs = {j["id"]: j for j in queue.snapshot(c)["pending"]}
    assert [jobs[x]["task"] for x in (a, b, d, e)] == ["Redraw", "Extend", "import", "Enhance · Face"]
    g = queue.snapshot(c, group="task")
    assert [(x["key"], x["count"]) for x in g["groups"]] == [("Redraw", 1), ("Extend", 1), ("import", 1), ("Enhance · Face", 1)]
    assert [j["seed"] for j in queue.snapshot(c, sort="task")["pending"]] == [4, 2, 3, 1]  # Enhance, Extend, import, Redraw
    assert [j["seed"] for j in queue.snapshot(c, q="redraw")["pending"]] == [1]


def test_a_job_says_it_waits_for_memory_only_while_a_card_that_takes_jobs_waits_for_it(env):
    """The words stayed after the card that waited was stopped, or memory was free again: a job seemed to wait for
    memory the machine had."""
    from types import SimpleNamespace
    c, fc, client = env
    a, b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    say = f"{jobqueue.MEMORY_WAIT} It needs 54 GB and 28 GB are free."
    c.execute("UPDATE queue SET why = ? WHERE id IN (?, ?)", (say, a, b))
    cards = [SimpleNamespace(id="gpu0", waits=True, waits_for=a, aside=False, silent_since=None),
             SimpleNamespace(id="gpu1", waits=True, waits_for=b, aside=False, silent_since=None)]
    engines.set_stopped(c, "gpu1", True)
    jobqueue._waits_said(c, cards)
    why = dict(c.execute("SELECT id, why FROM queue").fetchall())
    assert why[a] == say and why[b] is None and not cards[1].waits  # gpu1 is stopped: nothing waits for it
    cards[0].waits_for = None  # gpu0 took a job, or memory was free
    jobqueue._waits_said(c, cards)
    assert c.execute("SELECT why FROM queue WHERE id = ?", (a,)).fetchone()[0] is None


def test_a_job_that_saved_no_file_fails_saying_so(env):
    """The engine says it finished, and its Save Image saved nothing: the job was done, and nothing was anywhere.
    It fails, says why, and is listed with the failed jobs."""
    from app import failed
    c, fc, client = env
    fc.saves_nothing = True
    a = jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    tick(c, client)
    t0 = time.time()
    while c.execute("SELECT state FROM queue WHERE id = ?", (a,)).fetchone()[0] != "failed":
        assert time.time() - t0 < 10
        time.sleep(0.05)
        tick(c, client)
    assert c.execute("SELECT error FROM queue WHERE id = ?", (a,)).fetchone()[0] == jobqueue.NO_FILE
    assert [g["error"] for g in failed.groups(c, None)] == [jobqueue.NO_FILE]


def test_a_job_the_engine_stopped_unasked_fails_and_one_cancelled_here_is_cancelled(env):
    """Interrupted on the engine (its own page, another program) while nobody cancelled it in ComfyShelf: it fails,
    saying so, never gone without a trace. Cancelled in ComfyShelf, it is cancelled."""
    c, fc, client = env
    fc.run_seconds = 30
    a, b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    jobqueue.set_paused(c, False)
    for pid, ours in ((a, False), (b, True)):
        tick(c, client)
        assert jobqueue.running(c)["id"] == pid
        started(fc, pid)
        if ours:
            jobqueue.cancel(c, client, [pid])
        else:
            with fc.lock:
                fc.interrupted.add(pid)
        t0 = time.time()
        while c.execute("SELECT state FROM queue WHERE id = ?", (pid,)).fetchone()[0] == "running":
            assert time.time() - t0 < 10
            time.sleep(0.05)
            tick(c, client)
    rows = dict(c.execute("SELECT id, state || ':' || coalesce(error, '') FROM queue").fetchall())
    assert rows[a] == f"failed:{jobqueue.UNASKED}" and rows[b] == "cancelled:cancelled"


def test_a_video_job_asks_its_engine_to_free_memory_as_it_runs_when_root_turned_it_on(env, monkeypatch):
    c, _fc, _client = env
    video = graph(1)
    video["99"] = {"class_type": "SaveVideo", "inputs": {"video": ["8", 0], "filename_prefix": "v", "format": "auto", "codec": "auto"}}
    a, b = jobqueue.add(c, video), jobqueue.add(c, graph(2))
    row = lambda i: c.execute("SELECT * FROM queue WHERE id = ?", (i,)).fetchone()  # noqa: E731
    assert "comfyshelf_ram_headroom" not in jobqueue._handed(c, row(a))  # off by default
    monkeypatch.setattr(jobqueue, "_video_release", lambda: 40)
    assert jobqueue._handed(c, row(a))["comfyshelf_ram_headroom"] == 0.4
    assert "comfyshelf_ram_headroom" not in jobqueue._handed(c, row(b))  # a picture's job: as ComfyUI does it


def _known(c, monkeypatch, all_, pid, ram_gb, free_gb, total_gb=64):
    """The machine's memory and what a job takes of it, as the queue knows them: this job's models were seen to take
    ram_gb, free_gb of total_gb are free, and each engine's own process holds nothing to speak of."""
    GIB = 2 ** 30
    c.execute("INSERT INTO needs (models, peak, at, ram) VALUES (?, 1, 0, ?) ON CONFLICT(models) DO UPDATE SET ram = excluded.ram",
              (jobqueue._key(jobqueue._models(c, pid)), ram_gb * GIB))
    c.commit()
    monkeypatch.setattr(jobqueue, "_memory", lambda policy_margin=0.0: dispatch.Memory(free=free_gb * GIB, total=total_gb * GIB, margin=0))
    monkeypatch.setattr(engines, "look", lambda e, *a, **k: None)
    for e in all_:
        e.ram = 0


def test_a_card_with_nothing_of_its_own_to_run_takes_inspect_jobs_beside_the_card_kept_for_them(two, monkeypatch):
    """Card 2 is kept for Inspect. Card 1 has no job of its own, or its first job waits for memory and none fits
    beside it: it takes Inspect jobs rather than sit idle with thousands of them waiting. Its own job comes first as
    soon as it can run."""
    from app import side
    assert jobqueue.INSPECT_LANE == side.INSPECT
    c, fcs, all_ = two
    fcs[0].run_seconds, fcs[1].run_seconds = 30, 30
    monkeypatch.setattr(side, "reserved", lambda: 2)
    insp = [jobqueue.add(c, graph(s), lane=side.INSPECT) for s in range(10, 16)]
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    assert {on(c, insp[0]), on(c, insp[1])} == {"gpu0", "gpu1"}  # no job of its own: card 1 takes one too
    jobqueue.stop(c, all_)


def test_a_card_whose_first_job_waits_for_memory_takes_an_inspect_job_meanwhile_and_its_own_job_when_it_fits(two, monkeypatch):
    from app import side
    c, fcs, all_ = two
    fcs[0].run_seconds, fcs[1].run_seconds = 0.3, 30
    monkeypatch.setattr(side, "reserved", lambda: 2)
    insp = [jobqueue.add(c, graph(10, model="SDXL/heavy.safetensors"), lane=side.INSPECT)] + [jobqueue.add(c, graph(s), lane=side.INSPECT) for s in range(11, 15)]
    c.execute("UPDATE queue SET pin = 'gpu1' WHERE id = ?", (insp[0],))  # (so that card 2 is the one at work for the half minute)
    c.commit()
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    assert on(c, insp[0]) == "gpu1" and on(c, insp[1]) == "gpu0"
    done = lambda p: c.execute("SELECT state FROM queue WHERE id = ?", (p,)).fetchone()[0] == "done"  # noqa: E731
    deadline = time.time() + 10
    while not done(insp[1]) and time.time() < deadline:
        jobqueue.set_paused(c, True)  # (nothing more handed out while card 1 finishes)
        jobqueue.tick(c, all_)
        time.sleep(0.05)
    # a video first in line, for card 1: it needs 50 GB. 60 of 64 are free, and 30 of those are kept for the job card 2
    # is still reading in
    video = jobqueue.add(c, graph(1, model="SDXL/big.safetensors"), front=True)
    _known(c, monkeypatch, all_, insp[0], ram_gb=30, free_gb=60)
    _known(c, monkeypatch, all_, video, ram_gb=50, free_gb=60)
    all_.all[1].loading_until = time.time() + 600
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    assert on(c, video) is None
    assert c.execute("SELECT why FROM queue WHERE id = ?", (video,)).fetchone()[0].startswith(jobqueue.MEMORY_WAIT)  # it waits, and says so
    assert on(c, insp[2]) == "gpu0"  # and card 1 runs an Inspect job meanwhile, rather than nothing
    # there is room now: the video is card 1's next job, before any more Inspect
    all_.all[1].loading_until = 0  # card 2's models are in: nothing more is kept for its job
    deadline = time.time() + 10
    while on(c, video) is None and time.time() < deadline:
        jobqueue.tick(c, all_)
        time.sleep(0.05)
    assert on(c, video) == "gpu0" and on(c, insp[3]) is None  # the video before any more Inspect
    jobqueue.stop(c, all_)


def test_memory_is_kept_for_another_cards_job_only_while_it_reads_its_models_in(two, monkeypatch):
    """What the other card's job will take is kept back while that job may still be loading. Once its models are in,
    the machine's free memory shows them: kept back for good, a card running job after job with the same models held
    memory it never took, and the line's first job waited for nothing."""
    c, fcs, all_ = two
    fcs[0].run_seconds, fcs[1].run_seconds = 30, 30
    first, second = jobqueue.add(c, graph(1, model="SDXL/a.safetensors")), jobqueue.add(c, graph(2, model="SDXL/b.safetensors"))
    _known(c, monkeypatch, all_, first, ram_gb=30, free_gb=40)
    _known(c, monkeypatch, all_, second, ram_gb=30, free_gb=40)
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    took = next(e for e in all_ if e.id == on(c, first))
    assert on(c, second) is None  # 40 free, 30 kept for the first while it loads: the second (30) waits
    assert took.loading_until > time.time()
    took.loading_until = 0  # its models are in (the free memory, 40 GB, is what is left with them loaded)
    jobqueue.tick(c, all_)
    assert on(c, second) not in (None, took.id)
    # a job whose models the card holds already reads nothing in: nothing is kept for it
    other = next(e for e in all_ if e is not took)
    assert other.loading_until > time.time()
    jobqueue.stop(c, all_)


def test_what_the_nodes_are_is_asked_of_another_engine_when_the_first_does_not_answer(two):
    """A window that reads a workflow needs the nodes' definitions. They are the same on every engine of the machine:
    with the first engine silent (loading a model, restarting), another one says them. What only that engine can do
    (run a job) still says it is not reachable."""
    c, fcs, all_ = two
    engines.share_answers(all_)  # (as the app does of the machine's engines)
    first, other = all_.all[0].client, all_.all[1].client
    there = other.object_info(cache_s=0)
    assert there and "KSampler" in there
    first.timeout = 0.5
    first.set_url("http://127.0.0.1:9")  # nothing answers there
    assert first.object_info(cache_s=0) == there
    assert first.node("KSampler", cache_s=0) == there["KSampler"]
    assert first.known(("KSampler",)).node("KSampler") == there["KSampler"]  # and for a request that must not wait
    with pytest.raises(comfy.ComfyError, match="not reachable"):
        first.queue_prompt({"1": {"class_type": "KSampler", "inputs": {}}})
    # no engine answers: what was said before is given, at any age, and nothing waits for the engines again
    other.set_url("http://127.0.0.1:9")
    first._cache = {k: (0.0, v) for k, (_, v) in first._cache.items()}  # said long ago
    t0 = time.time()
    assert first.object_info(cache_s=300) == there and first.object_info(cache_s=0) == there
    assert first.node("KSampler", cache_s=0) == there["KSampler"] and time.time() - t0 < 0.4
    with pytest.raises(comfy.ComfyError, match="not reachable at http://127.0.0.1:9"):  # never said: nothing to give
        first.node("NeverSaid", cache_s=0)
    with pytest.raises(comfy.ComfyError, match="not reachable"):  # the engine's state now is never an old answer
        first.queue()


def test_two_engines_handed_the_same_picture_at_once_both_get_it(tmp_path):
    """Inspect with several checkers makes several jobs of one picture, and several engines take them at the same
    moment. Written under one shared name before the rename, the second writer lost its file to the first and its job
    failed: "The file ... is gone from the library", of a picture that was there."""
    import threading

    from app import whole
    target = tmp_path / "shelf-abc.png"
    data = b"x" * 200_000
    failed: list = []
    go = threading.Barrier(16)

    def write():
        go.wait()
        try:
            for _ in range(20):
                whole.write(target, data)
        except OSError as e:
            failed.append(e)
    ts = [threading.Thread(target=write) for _ in range(16)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not failed and target.read_bytes() == data
    assert [f.name for f in tmp_path.iterdir()] == ["shelf-abc.png"]  # nothing left behind


def test_a_picture_that_cannot_be_copied_is_not_said_to_be_gone(env, tmp_path, monkeypatch):
    c, _fc, client = env
    pic = tmp_path / "there.png"
    pic.write_bytes(b"png")
    job = {"inputs": json.dumps([[str(pic), "shelf-there.png"]]), "profile": 1}
    monkeypatch.setattr(comfy.Client, "upload", lambda self, data, name: (_ for _ in ()).throw(OSError(28, "No space left on device")))
    with pytest.raises(comfy.ComfyError, match=r"there\.png could not be copied into the engine's input folder\. No space left on device\."):
        jobqueue.hand_in(c, job, client)
    with pytest.raises(comfy.ComfyError, match="none.png is gone from the library"):
        jobqueue.hand_in(c, {"inputs": json.dumps([[str(tmp_path / "none.png"), "shelf-none.png"]]), "profile": 1}, client)


class Heard:
    """An engine's live side as the queue reads it (monitor.Monitor): connected, and when it last said anything."""
    def __init__(self, heard):
        self.connected, self.heard, self.connected_at = True, heard, 0.0


def test_an_engine_that_stops_working_on_its_job_gives_it_back_and_is_restarted(two, monkeypatch):
    """A card's driver failed: its engine still answers, and its job never moves again. After the time the setting
    allows with no sign of work, the job is first in line for the other card, the engine is left alone and restarted,
    and it is the queue's again once it answers with nothing in its queue."""
    from app import manager
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 60
    asked: list = []
    monkeypatch.setattr(manager, "engine", lambda action, service=None: asked.append((action, service)))
    monkeypatch.setattr(jobqueue, "_stall_minutes", lambda: 30)
    a, b = (jobqueue.add(c, graph(s)) for s in (1, 2))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    stuck = next(r for r in jobqueue.running_jobs(c) if r["engine"] == "gpu1")
    c.execute("UPDATE queue SET started_at = ? WHERE id = ?", (time.time() - 3600, stuck["id"]))
    c.commit()
    jobqueue.set_paused(c, True)
    all_.all[0].monitor, all_.all[1].monitor = Heard(time.time()), Heard(time.time() - 20 * 60)
    jobqueue.tick(c, all_)
    assert len(jobqueue.running_jobs(c)) == 2 and not all_.all[1].stuck_since  # 20 minutes: a long step, a slow disk
    all_.all[1].monitor = Heard(time.time() - 31 * 60)
    jobqueue.tick(c, all_)
    assert [r["engine"] for r in jobqueue.running_jobs(c)] == ["gpu0"]
    assert jobqueue.waiting_ids(c)[0] == stuck["id"] and on(c, stuck["id"]) is None  # first in line, for any card
    eng = all_.all[1]
    assert eng.stuck_since and "restart the machine" in eng.why
    t0 = time.time()
    while not asked:
        assert time.time() - t0 < 5
        time.sleep(0.02)
    assert asked == [("restart", engines.service(1))]
    # still holding the job it never ends: left alone, whatever waits
    jobqueue.set_paused(c, False)
    eng.stuck_since -= 10
    jobqueue.tick(c, all_)
    assert eng.stuck_since and all(r["engine"] == "gpu0" for r in jobqueue.running_jobs(c))
    # restarted: it knows nothing, and takes the job
    with fcs[1].lock:
        fcs[1].pending.clear()
    fcs[1].interrupted.add(stuck["id"]); fcs[1].forget = True
    t0 = time.time()
    while fcs[1].running is not None:
        assert time.time() - t0 < 5
        time.sleep(0.02)
    fcs[1].interrupted.discard(stuck["id"]); fcs[1].history.pop(stuck["id"], None)
    eng.monitor = Heard(time.time())
    jobqueue.tick(c, all_)
    assert not eng.stuck_since and on(c, stuck["id"]) == "gpu1"
    # stuck again on its first job since: the restart did not help. Sooner this time, and it is left alone for root
    c.execute("UPDATE queue SET started_at = ? WHERE id = ?", (time.time() - 3600, stuck["id"]))
    c.commit()
    eng.monitor = Heard(time.time() - 11 * 60)
    jobqueue.tick(c, all_)
    assert eng.stuck_since and "started by hand" in eng.why and asked == [("restart", engines.service(1))]  # not restarted a second time
    with fcs[1].lock:
        fcs[1].pending.clear()
    eng.stuck_since -= 10
    jobqueue.tick(c, all_)
    assert eng.stuck_since and on(c, stuck["id"]) != "gpu1"


def test_a_cancelled_job_its_engine_never_stops_is_cancelled_all_the_same(two, monkeypatch):
    """Cancel pressed, and the engine neither stops the job nor says anything for two minutes: the job is cancelled in
    the queue, not "Cancelling" for ever, and its engine is restarted."""
    from app import manager
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 60
    asked: list = []
    monkeypatch.setattr(manager, "engine", lambda action, service=None: asked.append((action, service)))
    a = jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    run = jobqueue.running_jobs(c)[0]
    eng = all_.of(run)
    eng.monitor = Heard(time.time())
    monkeypatch.setattr(eng.client, "interrupt", lambda pid: None)  # told, and deaf
    jobqueue.cancel(c, all_, [a], wait=False)
    jobqueue.tick(c, all_)
    assert jobqueue.running_jobs(c) and not eng.stuck_since  # just told: given time
    jobqueue.stopping[a] = time.time() - 200
    c.execute("UPDATE queue SET started_at = ? WHERE id = ?", (time.time() - 3600, a))
    c.commit()
    eng.monitor = Heard(time.time() - 30)
    jobqueue.tick(c, all_)
    assert jobqueue.running_jobs(c)  # it still says something: stopping in its own time (a long node)
    eng.monitor = Heard(time.time() - 200)
    jobqueue.tick(c, all_)
    assert not jobqueue.running_jobs(c) and not jobqueue.waiting_ids(c) and eng.stuck_since
    assert c.execute("SELECT state FROM queue WHERE id = ?", (a,)).fetchone()[0] == "cancelled"
    t0 = time.time()
    while not asked:
        assert time.time() - t0 < 5
        time.sleep(0.02)


def test_a_running_job_is_kept_room_for_the_steps_it_has_still_to_run(env):
    """The last such job took the most at its decode, at the very end. Three minutes after it started, the one running
    now was taken to hold all it ever would, and a second job was started beside it: both ran out of memory at their
    decodes. It is kept room for until it is past that step, and for nothing after."""
    from app import steps
    c, fc, client = env
    g = graph(1)
    a = jobqueue.add(c, g)
    sampler = next(k for k, n in g.items() if n["class_type"] == "KSampler")
    decode = next(k for k, n in g.items() if n["class_type"] == "VAEDecode")
    ran = [{"node": sampler, "at": 5, "ram": 20 * GB, "most": 22 * GB}, {"node": decode, "at": 300, "ram": 21 * GB, "most": 48 * GB}]
    steps.kept_for(c, a, jobqueue._models(c, a), jobqueue._size(c, a), ran)
    eng = engines.Engine("gpu0", client)
    long_ago = time.time() + 1000  # (well past the time a job may take to read its models in)
    assert jobqueue._to_come(c, eng, a, None, long_ago) is None           # the engine has not said where the job is: as before
    eng.job_node, eng.job_steps = sampler, ran[:1]
    assert jobqueue._to_come(c, eng, a, None, long_ago) == 48 * GB        # sampling: the decode is still to come
    eng.job_node, eng.job_steps = "999", ran                               # past the decode, at a node never seen: nothing more
    assert jobqueue._to_come(c, eng, a, None, long_ago) == 0


def test_a_video_that_became_an_earlier_version_since_the_job_was_queued_is_taken_from_where_it_is(tmp_path, monkeypatch):
    """Two jobs made of one video. The first to finish moves the video beside what it made (its earlier version). The
    second, on an engine that never had the video, used to fail: "gone from the library"."""
    import sqlite3
    from app import comfy, engine_files
    monkeypatch.setattr(engine_files, "record", lambda *a, **k: None)
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE images (path TEXT, sha256 TEXT, missing INT, profile INT)")
    c.execute("CREATE TABLE artifacts (path TEXT, sha256 TEXT, profile INT)")
    sha = "6577beecb4fee2c8" + "0" * 48
    now = tmp_path / "artifacts" / "original-6577beecb4fee2c8.mp4"
    now.parent.mkdir()
    now.write_bytes(b"video")
    c.execute("INSERT INTO artifacts VALUES (?,?,?)", (str(now), sha, 3))
    sent = []

    class Engine:
        def _own(self, folder):
            return tmp_path / "input"

        def upload_image(self, path, name):
            path.read_bytes()
            sent.append((path, name))
            return name
    (tmp_path / "input").mkdir()
    job = {"inputs": json.dumps([[str(tmp_path / "gallery" / "clip.mp4"), "shelf-6577beecb4fee2c8.mp4"]]), "profile": 3}
    jobqueue.hand_in(c, job, Engine())
    assert sent == [(now, "shelf-6577beecb4fee2c8.mp4")]
    with pytest.raises(comfy.ComfyError, match="The file clip.mp4 is gone from the library"):
        jobqueue.hand_in(c, {**job, "profile": 4}, Engine())  # another space's: not theirs to take


def test_an_engine_that_answers_nothing_any_more_gives_its_job_back_and_is_restarted(two, monkeypatch):
    """An engine hung: it took connections and said nothing, for eight hours. Its job stayed "running", it ran alone
    (a retry), so the other card was given nothing, and thousands of jobs waited. After the time the setting allows,
    the job is first in line for any card and the engine is restarted."""
    from app import manager
    c, fcs, all_ = two
    for fc in fcs:
        fc.run_seconds = 60
    asked: list = []
    monkeypatch.setattr(manager, "engine", lambda action, service=None: asked.append((action, service)))
    monkeypatch.setattr(jobqueue, "_stall_minutes", lambda: 30)
    monkeypatch.setattr(engines, "probe", lambda eng: None)
    jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2)), jobqueue.add(c, graph(3))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    hung = next(r for r in jobqueue.running_jobs(c) if r["engine"] == "gpu1")
    eng = all_.all[1]
    eng.client.timeout = 0.3
    eng.client.set_url("http://127.0.0.1:9")  # nothing answers there
    jobqueue.set_paused(c, True)
    eng.silent_since = time.time() - 20 * 60
    jobqueue.tick(c, all_)
    assert len(jobqueue.running_jobs(c)) == 2 and not eng.stuck_since  # 20 minutes: it may be reading a model from a slow disk
    eng.silent_since = time.time() - 31 * 60
    jobqueue.tick(c, all_)
    assert [r["engine"] for r in jobqueue.running_jobs(c)] == ["gpu0"]
    assert jobqueue.waiting_ids(c)[0] == hung["id"] and on(c, hung["id"]) is None  # first in line, for any card
    assert eng.stuck_since and eng.why
    t0 = time.time()
    while not asked:
        assert time.time() - t0 < 5
        time.sleep(0.02)
    assert asked == [("restart", engines.service(1))]
