"""A request's work stops when its client goes away (app/cancellable.py)."""
from __future__ import annotations

import asyncio
import time

import pytest
from fastapi import APIRouter, FastAPI

from app import cancellable, db

SLOW = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 400000000) SELECT COUNT(*) FROM n"  # minutes, left alone


@pytest.fixture
def served(tmp_path):
    """An app put together as ComfyShelf's is (web.create_app), with a route that reads for minutes and one that
    writes: (the app, what the routes saw)."""
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    saw: dict = {}

    def slow():
        c = saw["c"] = db.connect()
        c.execute("CREATE TABLE IF NOT EXISTS t (x)")
        c.execute("INSERT INTO t VALUES (1)")  # written, not committed: undone when the work is stopped
        saw["n"] = c.execute(SLOW).fetchone()[0]
        return {"n": saw["n"]}

    def quick():
        return {"n": db.connect().execute("SELECT 41 + 1").fetchone()[0]}

    router = APIRouter()
    for method, path, fn in (("GET", "/api/slow", slow), ("POST", "/api/slow", slow), ("GET", "/api/quick", quick), ("GET", "/slow", slow)):
        router.add_api_route(path, cancellable.stoppable(db.owned(fn)), methods=[method])
    app = FastAPI()
    app.exception_handler(cancellable.Gone)(cancellable.gone)
    app.include_router(router)
    app.add_middleware(cancellable.StopsWithClient)
    yield app, saw
    db._local.__dict__.clear()


def ask(app, method: str, path: str, leaves_after: float | None, wait: float = 60):
    """One request to the app, its client going away after `leaves_after` seconds (None: it stays). (status, seconds
    the app worked: `wait` when it was still at it)."""
    async def run():
        sent, asked = [], [False]

        async def receive():
            if not asked[0]:
                asked[0] = True
                return {"type": "http.request", "body": b"", "more_body": False}
            await asyncio.sleep(3600 if leaves_after is None else leaves_after)
            return {"type": "http.disconnect"}

        async def send(m):
            sent.append(m)
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "path": path, "raw_path": path.encode(),
                 "query_string": b"", "headers": [], "client": ("127.0.0.1", 1), "server": ("127.0.0.1", 80), "scheme": "http", "root_path": ""}
        t0 = time.time()
        work = asyncio.ensure_future(app(scope, receive, send))
        done, _ = await asyncio.wait({work}, timeout=wait)
        if not done:
            return None, wait
        work.result()
        return next((m["status"] for m in sent if m["type"] == "http.response.start"), None), time.time() - t0
    return asyncio.run(run())


def test_a_read_nobody_waits_for_is_stopped_and_what_it_wrote_is_undone(served):
    app, saw = served
    status, took = ask(app, "GET", "/api/slow", leaves_after=0.3)
    assert status == cancellable.GONE and took < 5 and "n" not in saw
    assert not saw["c"].in_transaction  # undone: the connection is the next request's, and nothing holds the database
    assert ask(app, "GET", "/api/quick", leaves_after=None)[0] == 200  # the same thread's connection works on
    assert ask(app, "GET", "/api/quick", leaves_after=0)[0] in (200, cancellable.GONE)
    assert ask(app, "GET", "/api/quick", leaves_after=None)[0] == 200


def test_a_change_is_carried_out_whoever_waits_and_so_is_a_page(served):
    app, saw = served
    for method, path in (("POST", "/api/slow"), ("GET", "/slow")):  # not a read of the API: never stopped
        saw.clear()
        status, took = ask(app, method, path, leaves_after=0.2, wait=1.5)
        assert status is None and took == 1.5, (method, path)  # still at it
        saw["c"].interrupt()  # (the test's own, so that its thread ends)
        time.sleep(0.3)
