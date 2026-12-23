"""A request whose work stops when nobody waits for its answer any more.

A search box asks again at each pause in the typing, and the page drops the request it no longer wants. Without this
the server would still work the dropped one out to the end, in a worker thread, beside the one that is wanted.
answer() runs the work in a worker thread as any request's is, watches for the client going away, and then tells
the database to stop what it is doing for that request (sqlite3's interrupt): the work ends there, and what it had
written (temporary tables) is undone."""
from __future__ import annotations

import asyncio
import sqlite3
import threading
from collections.abc import Callable
from typing import Any

from fastapi import Request, Response
from starlette.concurrency import run_in_threadpool

from . import db

GONE = 499  # the status of an answer nobody reads (the client closed the request)
AGAIN = 0.02  # seconds between two tells to stop: one that falls between two statements stops nothing


async def _gone(request: Request) -> None:
    while (await request.receive())["type"] != "http.disconnect":
        pass


async def answer(request: Request, work: Callable[[sqlite3.Connection], Any]) -> Any:
    """What work(c) returns, c the worker thread's connection; a 499 with nothing in it when the client went away
    first, the work stopped."""
    lock = threading.Lock()
    at: dict[str, Any] = {"c": None, "over": False}

    def job():
        c = db.connect()
        with lock:
            at["c"] = c
        try:
            return work(c)
        except BaseException:
            c.rollback()
            raise
        finally:
            with lock:  # from here on the connection is another request's: never told to stop for this one
                at["over"] = True

    run = asyncio.ensure_future(run_in_threadpool(job))
    gone = asyncio.ensure_future(_gone(request))
    try:
        await asyncio.wait({run, gone}, return_when=asyncio.FIRST_COMPLETED)
        if run.done():
            return run.result()
        while not run.done():
            with lock:
                if not at["over"] and at["c"] is not None:
                    at["c"].interrupt()
            await asyncio.wait({run}, timeout=AGAIN)
        if (e := run.exception()) and not isinstance(e, sqlite3.OperationalError):
            raise e
        return Response(status_code=GONE)
    finally:
        gone.cancel()
