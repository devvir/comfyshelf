"""Large JSON answers travel small, and one the page already holds is not sent again.

What the canvas reads first (every node type the engine has, GET /api/canvas/nodes) is several megabytes of JSON. Sent
as it was, a phone on a slow link waited on it at every opening, and the canvas's fields take no typing until it is
in. Any JSON answer of some size is now sent compressed when the page says it reads that (nearly always), which makes
it about a tenth, and carries a mark of its content (ETag): a page that still holds the same answer is told so in a
few bytes (304) instead of being sent it again. Only an answer whose route says the browser may keep it (KEPT) is
marked: what a user's library holds is not left in a browser's store.

Only JSON is touched. Pictures and videos are compressed already, and the stream of events must leave as it is
written, each event at once."""
from __future__ import annotations

import gzip
import hashlib

KEPT = "private, no-cache"  # a route's Cache-Control for an answer the browser may keep, and asks about every time
SMALL = 1400  # bytes: an answer that fits one packet gains nothing
LEVEL = 5


def _header(headers: list, name: bytes) -> bytes:
    return next((v for k, v in headers if k.lower() == name), b"")


class Squeeze:
    """Around the whole app (web.create_app)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        asked = {k.lower(): v for k, v in scope.get("headers") or []}
        reads_gzip = b"gzip" in asked.get(b"accept-encoding", b"")
        has = asked.get(b"if-none-match", b"")
        start: dict | None = None
        held: list[bytes] = []
        ours = False

        async def answer(message):
            nonlocal start, ours
            if message["type"] == "http.response.start":
                h = message.get("headers") or []
                ours = (message["status"] == 200 and _header(h, b"content-type").startswith(b"application/json")
                        and not _header(h, b"content-encoding"))
                if not ours:
                    return await send(message)
                start = message  # held until the whole answer is here
                return None
            if message["type"] != "http.response.body" or not ours:
                return await send(message)
            held.append(message.get("body", b""))
            if message.get("more_body"):
                return None
            body = b"".join(held)
            headers = [(k, v) for k, v in start.get("headers") or [] if k.lower() not in (b"content-length", b"etag")]
            if len(body) >= SMALL and scope["method"] == "GET" and _header(headers, b"cache-control") == KEPT.encode():
                mark = b'"' + hashlib.blake2b(body, digest_size=12).hexdigest().encode() + b'"'
                headers.append((b"etag", mark))
                if has and mark in has:  # (a browser may send it marked weak, W/"...", after a proxy)
                    await send({**start, "status": 304, "headers": [(k, v) for k, v in headers if k.lower() != b"content-type"]})
                    return await send({"type": "http.response.body", "body": b""})
            if len(body) >= SMALL and reads_gzip:
                body = gzip.compress(body, LEVEL)
                headers += [(b"content-encoding", b"gzip"), (b"vary", b"Accept-Encoding")]
            headers.append((b"content-length", str(len(body)).encode()))
            await send({**start, "headers": headers})
            await send({"type": "http.response.body", "body": body})

        await self.app(scope, receive, answer)
