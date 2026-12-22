"""Failed jobs are kept until seen to (app/failed.py): listed by how they failed, queued again as they were, dismissed."""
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
