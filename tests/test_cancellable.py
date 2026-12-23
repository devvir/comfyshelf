"""A request's work stops when its client goes away (app/cancellable.py)."""
from __future__ import annotations

import asyncio
import time

import pytest

from app import cancellable, db

SLOW = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 400000000) SELECT COUNT(*) FROM n"  # minutes, left alone


class Client:
    """A request as the server sees it: its client goes away after `after` seconds (None: stays)."""

    def __init__(self, after: float | None):
        self.after, self.asked = after, False

    async def receive(self):
        if not self.asked:
            self.asked = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await asyncio.sleep(3600 if self.after is None else self.after)
        return {"type": "http.disconnect"}


@pytest.fixture
def base(tmp_path):
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    yield
    db._local.__dict__.clear()


def test_the_work_of_a_request_nobody_waits_for_is_stopped(base):
    seen = {}

    def work(c):
        seen["c"] = c
        c.execute("CREATE TEMP TABLE IF NOT EXISTS t (x)")
        c.execute("INSERT INTO t VALUES (1)")
        return c.execute(SLOW).fetchone()[0]
    t0 = time.time()
    r = asyncio.run(cancellable.answer(Client(0.2), work))
    assert r.status_code == cancellable.GONE and time.time() - t0 < 5
    assert not seen["c"].in_transaction  # what it had written is undone: the connection is the next request's


def test_a_request_that_is_waited_for_gets_its_answer_and_its_errors(base):
    assert asyncio.run(cancellable.answer(Client(None), lambda c: c.execute("SELECT 41 + 1").fetchone()[0])) == 42

    def wrong(c):
        raise ValueError("no")
    with pytest.raises(ValueError):
        asyncio.run(cancellable.answer(Client(None), wrong))
    # the client leaves after the answer was worked out: nothing is told to stop, the next work on the connection runs
    asyncio.run(cancellable.answer(Client(0), lambda c: 7))
    assert asyncio.run(cancellable.answer(Client(None), lambda c: c.execute("SELECT 5").fetchone()[0])) == 5
