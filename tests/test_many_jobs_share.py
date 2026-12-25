"""Many jobs queued at once leave the database to others between them (jobqueue.batch): a New task of thousands was one
write, and everything else that saves (a delete, stars) waited for its end."""
import sqlite3
import threading
import time

import pytest

from app import db, jobqueue
from tests.test_queue import env  # noqa: F401


def test_others_write_while_many_jobs_are_queued(env, monkeypatch):  # noqa: F811
    monkeypatch.setattr(jobqueue, "SLICE", 0.05)
    began, wrote, going = threading.Event(), [], [True]

    def other():
        c = sqlite3.connect(db._path, timeout=5)
        began.wait()
        c.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('test.share', '1')")
        c.commit()
        wrote.append(going[0])  # while the jobs were still being queued
        c.close()
    t = threading.Thread(target=other)
    t.start()
    c = db.connect()
    with jobqueue.batch(c) as breathe:
        end = time.monotonic() + 5
        while time.monotonic() < end and not wrote:
            jobqueue.add(c, {"1": {"class_type": "SaveImage", "inputs": {}}})
            began.set()
            time.sleep(0.005)  # a job of a real workflow
            breathe()
        going[0] = False
    t.join()
    assert wrote == [True]
    c.execute("DELETE FROM settings WHERE key = 'test.share'")
    jobqueue.clear(c)
    c.commit()


def test_a_batch_that_fails_halfway_says_the_jobs_it_saved(env, monkeypatch):  # noqa: F811
    said = []
    monkeypatch.setattr(jobqueue.events, "emit", lambda name, *a, **kw: said.append((name, kw.get("ids"))))
    monkeypatch.setattr(jobqueue, "SLICE", 0)
    c, ids = db.connect(), []
    with pytest.raises(ValueError):
        with jobqueue.batch(c) as breathe:
            for i in range(3):
                ids.append(jobqueue.add(c, {"1": {"class_type": "SaveImage", "inputs": {}}}))
                if i == 2:
                    raise ValueError
                breathe()
    c.rollback()
    assert ("job.queued", ids[:2]) in said
    assert {r[0] for r in c.execute("SELECT id FROM queue")} >= set(ids[:2])
    jobqueue.clear(c)
    c.commit()


def test_a_file_stays_where_it_is_when_the_database_is_too_busy(tmp_path, monkeypatch):
    from app import trash
    src, to = tmp_path / "a.png", tmp_path / "trash"
    src.write_bytes(b"x")
    to.mkdir()
    c = sqlite3.connect(tmp_path / "x.db", timeout=0.05, isolation_level="")
    c.execute("CREATE TABLE t (a)")
    c.commit()
    other = sqlite3.connect(tmp_path / "x.db", isolation_level=None)
    other.execute("BEGIN IMMEDIATE")
    with pytest.raises(sqlite3.OperationalError):
        trash._turn(c, src, to)
    assert src.exists()
