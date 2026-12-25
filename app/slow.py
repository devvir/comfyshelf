"""Requests that took long, said in the library's log: how long, and what of it was waiting for a thread to start on it,
so a page that stood still can be explained afterwards. A stream or a file being sent is not one: only the time until
the route's own work is done counts."""
from __future__ import annotations

import contextvars
import functools
import logging
import time

log = logging.getLogger("comfyshelf.slow")
SECONDS = 5.0
came: contextvars.ContextVar[tuple[float, str] | None] = contextvars.ContextVar("came", default=None)  # when the request arrived, and what it asks


class Arrived:
    """ASGI middleware: notes when each request of the API came."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        token = came.set((time.monotonic(), f"{scope['method']} {scope['path']}"))
        try:
            await self.app(scope, receive, send)
        finally:
            came.reset(token)


def told(fn):
    """A route's function, its time said when it was long."""
    @functools.wraps(fn)
    def work(*a, **kw):
        began, ask = time.monotonic(), came.get()
        try:
            return fn(*a, **kw)
        finally:
            now = time.monotonic()
            if ask and now - ask[0] > SECONDS:
                log.warning("%s took %.1f s: %.1f s waiting to start, %.1f s of work", ask[1], now - ask[0], began - ask[0], now - began)
    return work
