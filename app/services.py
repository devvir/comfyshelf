"""A service an extension brings beside ComfyShelf (its own program, answering on this machine alone): the page reaches
it only through the extension's routes, which pass a request on with ComfyShelf's key (shelf_token) once they have
checked it."""
from __future__ import annotations

import asyncio
import contextlib
import functools
import http.client
import socket
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse

from . import shelf_token

PASSED = {"content-type", "cache-control", "content-length"}
TIMEOUT_S = 300
WAITING = ThreadPoolExecutor(64, "services")  # threads that wait for a service: their own, so a slow one or open event streams hold up nothing else


async def forward(request: Request, service: str, path: str, body: bytes | None, headers: dict[str, str], away: str) -> StreamingResponse:
    """A request passed on to an extension's service, and its answer as it comes: a file, or an event stream. service: the
    extension's id (its container: containers.py), or an address. The key goes as a bearer token. away: what is said when
    the service does not answer."""
    from . import containers
    at = urllib.parse.urlsplit(service if "://" in service else containers.address(service))
    conn = http.client.HTTPConnection(at.hostname or "127.0.0.1", at.port, timeout=TIMEOUT_S)
    token = shelf_token.headers().get(shelf_token.HEADER)
    sent = {**headers, **({"Authorization": f"Bearer {token}"} if token else {}), **({"Content-Type": "application/json"} if body and "Content-Type" not in headers else {})}
    target = path + (f"?{request.url.query}" if request.url.query else "")
    ask = functools.partial(asyncio.get_running_loop().run_in_executor, WAITING)
    try:
        await ask(functools.partial(conn.request, request.method, target, body or None, sent))
        line = conn.sock  # (the answer takes it over)
        answer = await ask(conn.getresponse)
    except OSError:
        conn.close()
        raise HTTPException(503, away) from None

    async def stream():
        try:
            while chunk := await ask(answer.read1, 65536):
                yield chunk
        finally:  # the page closed it, maybe: the thread waiting for the service's next event is let go, not left there
            with contextlib.suppress(OSError):
                line.shutdown(socket.SHUT_RDWR)
            answer.close()
            conn.close()
    return StreamingResponse(stream(), status_code=answer.status, headers={k: v for k, v in answer.getheaders() if k.lower() in PASSED})
