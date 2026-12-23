"""A request's work stops when nobody waits for its answer any more.

A page asks again as its user types, sorts or moves on, and drops the request it no longer wants (it aborts it:
web/src/api/client.ts). Without this the server would still work the dropped one out to the end, in a worker
thread, beside the one that is wanted: ten sorts clicked in a row would be ten lists worked out.

Two parts, both put in place for every route at once (web.create_app):
- StopsWithClient, around the whole app, watches each request that only reads (a GET under /api/) for its client
  going away;
- stoppable(), around each route's function, says which database connection works for the request. When the client
  goes, that connection is told to stop what it is doing (sqlite3's interrupt): the statement in hand ends there
  with an error, the route's work is undone as any failed route's is (db.owned), and the answer nobody reads is a
  bare 499.

Requests that change something (POST, PUT, DELETE) are never stopped: what was asked is done, whoever waits."""
from __future__ import annotations

import asyncio
import contextvars
import functools
import sqlite3
import threading

from fastapi import Response

GONE = 499  # the status of an answer nobody reads (the client closed the request)
AGAIN = 0.02  # seconds between two tells to stop: one that falls between two statements stops nothing


class Gone(Exception):
    """The request's client went away, and its work was stopped."""


class Ask:
    """One request that may be stopped: the connections working for it, and whether its client is gone."""

    def __init__(self):
        self.lock = threading.Lock()
        self.conns: set[sqlite3.Connection] = set()
        self.gone = False

    def join(self, c: sqlite3.Connection) -> None:
        with self.lock:
            self.conns.add(c)

    def leave(self, c: sqlite3.Connection) -> None:
        with self.lock:  # from here on the connection is another request's: never told to stop for this one
            self.conns.discard(c)

    def stop(self) -> None:
        with self.lock:
            for c in self.conns:
                c.interrupt()


asked: contextvars.ContextVar[Ask | None] = contextvars.ContextVar("asked", default=None)


def stoppable(fn):
    """A route's function, its thread's connection known to the request it works for while it runs."""
    from . import db

    @functools.wraps(fn)
    def work(*a, **kw):
        ask = asked.get()
        if ask is None:
            return fn(*a, **kw)
        c = db.connect()
        ask.join(c)
        try:
            return fn(*a, **kw)
        except sqlite3.OperationalError as e:
            if ask.gone:
                raise Gone() from e
            raise
        finally:
            ask.leave(c)
    return work


async def gone(_request, _e) -> Response:
    """The answer to a request that was stopped: nobody reads it."""
    return Response(status_code=GONE)


def stops(scope) -> bool:
    """Whether a request is one that is stopped with its client: one that only reads."""
    return scope["type"] == "http" and scope["method"] == "GET" and scope["path"].startswith("/api/")


class StopsWithClient:
    """ASGI middleware, outermost: the requests that only read are watched for their client going away, and their
    work is then stopped (the module's words)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if not stops(scope):
            return await self.app(scope, receive, send)
        ask = Ask()
        token = asked.set(ask)
        heard: asyncio.Queue = asyncio.Queue()  # what the client sends, passed on to the app: this is the one reader of it

        async def watch():
            while True:
                m = await receive()
                if m["type"] == "http.disconnect":
                    ask.gone = True
                heard.put_nowait(m)
                while ask.gone:  # until the route's work has ended (this task is then cancelled)
                    ask.stop()
                    await asyncio.sleep(AGAIN)

        async def hear():
            if ask.gone and heard.empty():
                return {"type": "http.disconnect"}
            return await heard.get()

        watcher = asyncio.ensure_future(watch())
        try:
            await self.app(scope, hear, send)
        finally:
            watcher.cancel()
            asked.reset(token)
