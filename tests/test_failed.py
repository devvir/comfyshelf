"""Failed jobs are kept until seen to (app/failed.py): listed by how they failed, queued again as they were, dismissed."""
import time

from app import failed, jobqueue, queue
from app.states import JOB

from .test_queue import env, graph  # noqa: F401 - the queue's own fixture


def _fail(c, pid, error, at=None):
    jobqueue._finish(c, pid, JOB.FAILED, error)
    if at is not None:
        c.execute("UPDATE queue SET finished_at = ? WHERE id = ?", (at, pid))
        c.commit()


def test_failed_jobs_stay_when_the_finished_ones_are_trimmed_and_are_listed_by_how_they_failed(env, monkeypatch):  # noqa: F811
    c, fc, client = env
    monkeypatch.setattr(jobqueue, "KEEP_FINISHED", 3)
    ids = [jobqueue.add(c, graph(s)) for s in range(12)]
    codec = "[Errno 22] Invalid argument: '<none>'\nTraceback (most recent call last):\n  File \"nodes.py\", line 1"
    for i, pid in enumerate(ids[:4]):
        _fail(c, pid, codec, at=100 + i)
    _fail(c, ids[4], "Allocation on device", at=50)
    for pid in ids[5:]:
        jobqueue._finish(c, pid, JOB.DONE)
    from app import db
    db.set_setting(c, jobqueue.IDLE, "9e12")  # the run they were counted in is over: only the last three finished jobs are kept
    jobqueue._trim(c)
    c.commit()
    assert c.execute("SELECT COUNT(*) FROM queue WHERE state = 'done'").fetchone()[0] == 3
    assert failed.count(c, None) == 5
    groups = failed.groups(c, None)
    assert [(g["error"], g["n"]) for g in groups] == [("[Errno 22] Invalid argument: '<none>'", 4), ("Allocation on device", 1)]  # the last to fail first
    listed = failed.jobs(c, None, groups[0]["key"])
    assert [j["id"] for j in listed] == ids[3::-1]  # newest first
    assert listed[0]["error"] == codec and listed[0]["seed"] == 3 and listed[0]["model"] == "juggernautXL"  # the error whole, the job as the Queue shows one
    assert failed.count(c, 99) == 0  # another space's: none
    assert jobqueue.graph_of(c, ids[0])["3"] == graph(0)["3"]  # still a job: New task and the canvas open it by its id
    # New task opens a job that makes an image; one that only looks at a picture (Inspect) has nothing to show there,
    # and its window loaded for ever: such a job says so, and is left out of what New task is given
    looks = jobqueue.add(c, {"1": {"class_type": "LoadImage", "inputs": {"image": "a.png"}}, "2": {"class_type": "ShelfHADM", "inputs": {"image": ["1", 0]}}}, task="Inspect")
    _fail(c, looks, "Allocation on device", at=60)
    by = {g["error"]: g for g in failed.groups(c, None)}
    assert (by["Allocation on device"]["n"], by["Allocation on device"]["tasks"]) == (2, 1) and by["[Errno 22] Invalid argument: '<none>'"]["tasks"] == 4
    remake = {j["id"]: j["remake"] for j in failed.jobs(c, None, "Allocation on device")}
    assert remake == {looks: False, ids[4]: True}
    assert failed.ids(c, None, "Allocation on device", tasks=True) == [ids[4]] and looks in failed.ids(c, None, "Allocation on device")


def test_a_failed_job_queued_again_is_the_job_it_was(env):  # noqa: F811
    c, fc, client = env
    ids = [jobqueue.add(c, graph(s)) for s in range(4)]
    c.execute("INSERT INTO submissions (prompt_id, gen_sig, status) VALUES (?, 's', 'queued')", (ids[0],))
    from app import jobvalues, placeholders
    from app.attributes import storage
    assert jobvalues.give(c, ids[0], 0, {"stars": 4})
    _fail(c, ids[0], "boom", at=10)
    _fail(c, ids[1], "boom", at=20)
    assert storage.image_values(c, "stars", 0, placeholders.sha_of(ids[0])) is None  # not among the gallery's values while it is a failed job
    assert c.execute("SELECT status FROM submissions WHERE prompt_id = ?", (ids[0],)).fetchone()[0] == "error"
    assert failed.again(c, [ids[0], ids[1], "nope"]) == 2
    line = [j["id"] for j in queue.snapshot(c)["pending"]]
    assert line == [ids[2], ids[3], ids[0], ids[1]]  # at the end, in the order they failed
    r = c.execute("SELECT state, error, finished_at, engine FROM queue WHERE id = ?", (ids[0],)).fetchone()
    assert tuple(r) == ("waiting", None, None, None)
    assert c.execute("SELECT status FROM submissions WHERE prompt_id = ?", (ids[0],)).fetchone()[0] == "queued"  # what it makes is its again
    assert storage.image_values(c, "stars", 0, placeholders.sha_of(ids[0])) == [4]  # and so are the stars it was given
    assert failed.count(c, None) == 0 and failed.again(c, ids) == 0  # nothing failed is left: nothing to queue
    _fail(c, ids[3], "boom")
    assert failed.again(c, [ids[3]], front=True) == 1
    assert [j["id"] for j in queue.snapshot(c)["pending"]][0] == ids[3]  # at the top


def test_a_failed_job_queued_again_runs_though_its_engine_remembers_the_failure(env):  # noqa: F811
    """The engine keeps how each job ended, by its id. Queued again, a job was handed over, its old failure was read as
    its end, and it failed at once without running."""
    from .test_queue import wait_done
    c, fc, client = env
    pid = jobqueue.add(c, graph(1))
    fc.fails = "boom"
    jobqueue.set_paused(c, False)
    wait_done(c, client, 1)
    assert failed.count(c, None) == 1 and pid in fc.history
    fc.fails = ""
    time.sleep(0.01)
    assert failed.again(c, [pid]) == 1
    wait_done(c, client, 1)
    assert [tuple(r) for r in c.execute("SELECT id, state FROM queue")] == [(pid, JOB.DONE)]


def test_dismissed_failed_jobs_are_gone_and_no_more_are_kept_than_the_setting_says(env, monkeypatch):  # noqa: F811
    c, fc, client = env
    ids = [jobqueue.add(c, graph(s)) for s in range(6)]
    for i, pid in enumerate(ids[:5]):
        _fail(c, pid, "boom", at=10 + i)
    assert failed.dismiss(c, [ids[0], ids[5]]) == 1  # the waiting job is not a failed one: left alone
    assert failed.count(c, None) == 4 and c.execute("SELECT state FROM queue WHERE id = ?", (ids[5],)).fetchone()[0] == "waiting"
    assert not c.execute("SELECT 1 FROM job_info WHERE id = ?", (ids[0],)).fetchone()
    from app import prefs
    now = prefs.now()
    kept = type("P", (), {"comfy": type("C", (), {"failed": type("F", (), {"kept": 2}), "machine": now.comfy.machine})})
    monkeypatch.setattr(prefs, "now", lambda: kept)
    jobqueue._trim(c)
    c.commit()
    assert failed.ids(c, None) == [ids[3], ids[4]]  # the two newest


def test_a_side_job_that_failed_is_not_kept(env, monkeypatch):  # noqa: F811
    c, fc, client = env
    from app import db
    monkeypatch.setattr(jobqueue, "KEEP_FINISHED", 0)
    db.set_setting(c, jobqueue.IDLE, "9e12")
    a, b = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    c.execute("UPDATE queue SET lane = 'side' WHERE id = ?", (a,))
    _fail(c, a, "boom", at=1)
    _fail(c, b, "boom", at=2)
    jobqueue._trim(c)
    c.commit()
    assert failed.ids(c, None) == [b] and not c.execute("SELECT 1 FROM queue WHERE id = ?", (a,)).fetchone()


def test_an_inspect_job_that_failed_is_kept(env):  # noqa: F811
    """An Inspect job has a lane of its own (the card kept for Inspect). It failed like any job of a card: listed
    among the failed jobs, queued again from there."""
    c, fc, client = env
    a = jobqueue.add(c, graph(1), task="Inspect", lane="inspect")
    _fail(c, a, "boom", at=1)
    c.commit()
    assert failed.ids(c, None) == [a] and failed.count(c, None) == 1
    assert failed.again(c, [a]) == 1 and c.execute("SELECT state FROM queue WHERE id = ?", (a,)).fetchone()[0] == "waiting"


def test_finished_jobs_are_trimmed_while_the_queue_never_runs_empty_and_the_run_is_still_counted(env, monkeypatch):  # noqa: F811
    """With jobs always waiting the queue was never empty, so no finished job was ever removed: the table grew by
    every job, and each job's end read them all. What the run made is counted beside, for when the queue does empty."""
    from app import events
    c, fc, client = env
    monkeypatch.setattr(jobqueue, "KEEP_FINISHED", 2)
    said = []
    monkeypatch.setattr(events, "emit", lambda name, *a, **d: said.append((name, d)))
    ids = [jobqueue.add(c, graph(s)) for s in range(8)]
    for pid in ids[:5]:
        jobqueue._finish(c, pid, JOB.DONE)
    jobqueue._finish(c, ids[5], JOB.FAILED, "boom")
    assert c.execute("SELECT COUNT(*) FROM queue WHERE state = 'done'").fetchone()[0] == 2  # two jobs still wait: trimmed all the same
    assert not [n for n, _ in said if n == "queue.empty"]
    jobqueue._finish(c, ids[6], JOB.DONE)
    jobqueue._finish(c, ids[7], JOB.DONE)
    assert [d for n, d in said if n == "queue.empty"] == [{"done": 7, "failed": 1}]  # every job of the run, though most are gone
    assert not c.execute("SELECT COUNT(*) FROM run_counts").fetchone()[0]  # the next run starts from nothing


def test_the_server_gives_freed_memory_back():
    from app import memory
    assert memory.frugal()  # glibc took both settings (the images and the tests run on it)


def test_signatures_are_worked_out_again_a_part_at_a_time(env, monkeypatch):  # noqa: F811
    import json

    from app import reindex, workflow
    c, fc, client = env
    monkeypatch.setattr(reindex, "PART", 2)
    for s in range(5):
        c.execute("INSERT INTO images (path, sha256, size, mtime_ns, graph_json, gen_sig) VALUES (?, ?, 1, 1, ?, 'old')", (f"{s}.png", str(s), json.dumps(graph(s))))
    c.execute("INSERT INTO images (path, sha256, size, mtime_ns) VALUES ('none.png', 'n', 1, 1)")
    reindex.resign(c)
    assert [r[0] for r in c.execute("SELECT gen_sig FROM images WHERE graph_json IS NOT NULL ORDER BY id")] == [workflow.signature(graph(s)) for s in range(5)]


def test_a_failed_job_keeps_the_node_and_the_traceback_under_its_message(env):  # noqa: F811
    """The message alone ("Invalid argument") does not say which node failed: what the engine says beside it is kept
    with the job. Its first line stays the message: what lists, groups and notices show."""
    from .test_queue import tick, wait_done
    c, fc, client = env
    fc.run_seconds = 0.05
    fc.fails = "Invalid argument: '<none>' returned 22"
    fc.fails_with = {"node_id": "7:4", "node_type": "SaveVideo", "exception_type": "av.error.ArgumentError",
                     "traceback": ['  File "nodes_video.py", line 120, in execute\n', '    video.save_to(path)\n']}
    a = jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    tick(c, client)
    wait_done(c, client, 1)
    error = c.execute("SELECT error FROM queue WHERE id = ?", (a,)).fetchone()[0]
    assert error.splitlines()[0] == fc.fails and "Node: SaveVideo (node 7:4)" in error and "av.error.ArgumentError" in error and "video.save_to(path)" in error
    assert [(g["error"], g["n"]) for g in failed.groups(c, None)] == [(fc.fails, 1)]
    assert c.execute("SELECT error FROM submissions WHERE prompt_id = ?", (a,)).fetchone() is None  # (no submission here)
