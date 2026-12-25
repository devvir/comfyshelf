"""An image that arrives while the running jobs' rows are being brought up to date (placeholders.sync): its row is
neither dropped nor given a second one."""
import sqlite3
import time

import pytest

from app import placeholders
from tests.test_queue import env  # noqa: F401


@pytest.fixture
def meanwhile(env, monkeypatch):  # noqa: F811
    """meanwhile(sql, *values): run on another connection between what sync reads first and what it writes."""
    path = env[0].execute("PRAGMA database_list").fetchone()[2]
    do, real = [], placeholders._due

    def due(c):
        got = real(c)
        while do:
            with sqlite3.connect(path) as other:
                other.execute(*do.pop())
            other.close()
        return got
    monkeypatch.setattr(placeholders, "_due", due)
    return lambda sql, *values: do.append((sql, values))


def _job(c, state, finished=None):
    from tests.test_queue import graph
    import json
    c.execute("INSERT INTO queue (id, position, state, graph, started_at, created_at, finished_at) VALUES ('j1', 0, ?, ?, ?, ?, ?)",
              (state, json.dumps(graph(1)), time.time(), time.time(), finished))
    c.commit()


def _rows(c):
    return [(r["id"], r["missing"], r["path"]) for r in c.execute("SELECT id, missing, path FROM images")]


def test_an_image_arriving_as_its_row_is_given_up_is_kept(env, meanwhile):  # noqa: F811
    c = env[0]
    _job(c, "running")
    assert placeholders.sync(c)
    (iid, _, _), = _rows(c)
    c.execute("UPDATE queue SET state = 'done', finished_at = ?", (time.time() - placeholders.ARRIVES_WITHIN - 1,))
    c.commit()
    meanwhile("UPDATE images SET missing = 0, sha256 = 'abc', path = '/x.png', job = 'j1' WHERE id = ?", iid)
    assert not placeholders.sync(c)
    assert _rows(c) == [(iid, 0, "/x.png")]


def test_a_job_whose_image_arrives_meanwhile_gets_no_second_row(env, meanwhile):  # noqa: F811
    c = env[0]
    _job(c, "running")
    meanwhile("INSERT INTO images (sha256, size, mtime_ns, path, missing, job) VALUES ('abc', 1, 1, '/x.png', 0, ?)", "j1")
    assert not placeholders.sync(c)
    assert [r[2] for r in _rows(c)] == ["/x.png"]
    assert not c.in_transaction
