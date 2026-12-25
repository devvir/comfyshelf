"""A full disk holds the queue instead of failing its jobs (app/room.py): one ran through thousands of them overnight."""
import time

import pytest

from app import disks, events, failed, jobqueue, manager, room
from app.states import JOB
from tests.test_queue import env, graph, tick, wait_done  # noqa: F401 - the queue's own fixture

FULL = "[Errno 28] No space left on device"


@pytest.fixture
def disk(env, monkeypatch):  # noqa: F811
    """disk(gb): the output's disk has this much free, seen as the machine's thread sees it."""
    now = {"free": 100.0}
    said = []
    monkeypatch.setattr(room, "_held", None)
    monkeypatch.setattr(disks, "last", None)

    def read():
        disks.last = [{"holds": ["Models"], "total": 10 ** 12, "free": 0}, {"holds": ["Output", "ComfyShelf data"], "total": 10 ** 12, "free": now["free"] * room.GB}]
        return disks.last
    monkeypatch.setattr(disks, "read", read)
    real = events.emit
    monkeypatch.setattr(events, "emit", lambda name, *a, **k: (said.append(k["why"]) if name == "queue.held" else None, real(name, *a, **k))[1])

    def set_(gb, seen=True):
        now["free"] = gb
        if seen:
            disks.read()
            room.look()
    set_.said = said
    set_(100)
    return set_


def _until_held(c, client):
    t0 = time.time()
    while not jobqueue.why_held(c):
        assert time.time() - t0 < 10, "the queue went on"
        tick(c, client)
        time.sleep(0.01)
    for _ in range(5):  # and nothing more is handed over
        tick(c, client)


def _states(c):
    return [r[0] for r in c.execute("SELECT state FROM queue ORDER BY position, created_at")]


def test_nothing_starts_while_the_disk_is_nearly_full_and_the_queue_goes_on_by_itself(env, disk):  # noqa: F811
    c, fc, client = env
    for s in range(3):
        jobqueue.add(c, graph(s))
    jobqueue.set_paused(c, False)
    disk(1.5)
    for _ in range(5):
        tick(c, client)
    assert _states(c) == [JOB.WAITING] * 3 and not jobqueue.paused(c)  # held, and nobody has to resume it
    assert "the output folder and ComfyShelf's data is almost full: 1.5 GB free" in jobqueue.why_held(c)
    disk(2.1)  # a little over the limit: not yet, or it would stop and go with every file
    assert jobqueue.why_held(c)
    disk(50)
    assert jobqueue.why_held(c) is None and len(disk.said) == 2 and disk.said[1] is None  # said once each way
    wait_done(c, client, 3)
    assert _states(c) == [JOB.DONE] * 3


def test_a_full_disk_of_models_holds_nothing(env, disk):  # noqa: F811
    assert room.short() is None  # (it has 0 free in every one of these tests)


def test_a_job_that_finds_the_disk_full_is_first_in_line_again_and_none_after_it_fails(env, disk):  # noqa: F811
    c, fc, client = env
    ids = [jobqueue.add(c, graph(s)) for s in range(4)]
    jobqueue.set_paused(c, False)
    fc.fails = FULL
    disk(0, seen=False)  # filled between two looks
    _until_held(c, client)
    line = [r[0] for r in c.execute("SELECT id FROM queue WHERE state = 'waiting' ORDER BY position, created_at")]
    assert line == ids and failed.count(c, None) == 0 and jobqueue.why_held(c)
    fc.fails = ""
    disk(50)
    wait_done(c, client, 4)
    assert _states(c) == [JOB.DONE] * 4


def test_a_full_disk_nobody_can_see_pauses_the_queue_and_says_why(env, disk):  # noqa: F811
    """The engine writes somewhere ComfyShelf does not know of: with no way to see when there is room, it is asked to resume."""
    c, fc, client = env
    for s in range(3):
        jobqueue.add(c, graph(s))
    jobqueue.set_paused(c, False)
    fc.fails = "OSError: " + FULL + ": '/tmp/x.png'"
    _until_held(c, client)
    assert _states(c) == [JOB.WAITING] * 3 and jobqueue.paused(c) and jobqueue.why_held(c) == room.UNKNOWN
    fc.fails = ""
    jobqueue.set_paused(c, False)
    assert jobqueue.why_held(c) is None
    wait_done(c, client, 3)
    jobqueue.set_paused(c, True)
    assert jobqueue.why_held(c) is None  # paused by someone: nothing to explain


def test_a_job_that_fails_of_itself_still_fails(env, disk):  # noqa: F811
    c, fc, client = env
    jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    fc.fails = "Prompt outputs failed validation"
    wait_done(c, client, 1)
    assert _states(c) == [JOB.FAILED]
    assert [room.no_space(x) for x in ("I/O error: No space left on device (os error 28)", "[Errno 122] Disk quota exceeded", "[Errno 5] Input/output error", "Errno 280", None)] \
        == [True, True, False, False, False]


def test_jobs_a_full_disk_failed_before_are_one_group_whatever_file_each_was_writing(env):  # noqa: F811
    c, fc, client = env
    ids = [jobqueue.add(c, graph(s)) for s in range(3)]
    for i, pid in enumerate(ids):
        jobqueue._finish(c, pid, JOB.FAILED, f"{FULL}: '/out/ComfyUI_{i}.png'\nNode: SaveImage")
    (g,) = failed.groups(c, None)
    assert (g["error"], g["n"]) == ("The disk was full.", 3)
    assert failed.jobs(c, None, g["key"])[0]["error"].startswith(FULL)  # each job's own error is whole
    assert failed.again(c, failed.ids(c, None, g["key"])) == 3
    assert [r[0] for r in c.execute("SELECT id FROM queue ORDER BY position")] == ids


def test_a_download_with_no_room_for_it_says_so_before_it_starts(tmp_path, monkeypatch):
    from collections import namedtuple
    d, other = (manager.Download(id=i, url="https://x/y", filename=n, folder="loras") for i, n in (("a", "big.safetensors"), ("b", "other.safetensors")))
    d.total, other.total, other.state = 5 * 10 ** 9, 4 * 10 ** 9, "downloading"
    monkeypatch.setattr(manager, "downloads", {"a": d, "b": other})
    monkeypatch.setattr(manager, "_root", lambda slot: tmp_path)
    free = {"n": 20}
    monkeypatch.setattr(manager.shutil, "disk_usage", lambda p: namedtuple("U", "total used free")(0, 0, free["n"] * 10 ** 9))
    manager._has_room(d, tmp_path / "x.part")
    free["n"] = 9  # room for this one alone, not for the two on their way
    with pytest.raises(OSError, match="big.safetensors needs 9.0 GB with the other downloads, and 7.0 GB can be used"):
        manager._has_room(d, tmp_path / "x.part")


BUILD = "The program was built for 1 devices\nBuild program log for 'Intel(R) Arc(TM) Pro B70 Graphics':\nerror: backend compiler failed build."


def test_a_fault_of_the_driver_is_tried_once_more_and_says_what_it_was(env, disk):  # noqa: F811
    c, fc, client = env
    pid = jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    fc.fails = BUILD
    t0 = time.time()
    while not c.execute("SELECT retried FROM queue").fetchone()[0]:
        assert time.time() - t0 < 10
        tick(c, client)
    fc.fails = ""  # it passed
    wait_done(c, client, 1)
    assert _states(c) == [JOB.DONE]
    fc.fails = BUILD  # and one that does not pass ends as a failure, after two runs
    pid = jobqueue.add(c, graph(2))
    wait_done(c, client, 2)
    row = c.execute("SELECT state, error, retried FROM queue WHERE id = ?", (pid,)).fetchone()
    assert (row["state"], row["retried"]) == (JOB.FAILED, 1)
    assert row["error"].splitlines()[0] == "The card's driver could not compile one of its programs. error: backend compiler failed build."
    assert BUILD in row["error"]
