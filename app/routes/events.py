"""The events of the space a page shows, as they happen (app/events.py), as a stream the page listens to."""
from __future__ import annotations

import asyncio
import json
import time

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from .. import events, may, users

router = APIRouter(dependencies=[may.anyone])
KEEPALIVE_S = 15  # a comment line this often: proxies and phones keep an idle stream open


def sent_to(profile: int, user: int | None):
    """Which events a page of this space and user is sent: the space's own and everyone's; one meant for a user
    (a download), that user's only."""
    return lambda e: (e.profile is None or e.profile == profile) and e.data.get("user") in (None, user)


@router.get("/api/events")
async def stream(request: Request, since: float = 0):
    """Server-sent events, one `data:` line each: {"name", "profile", "data", "at", "origin"}; the space's own, and
    everyone's (profile null). The first is {"name": "hello"}: a page that lost the stream gets it again when it is
    back, and should read again what it shows (what happened meanwhile was not kept for it).
    since: when the page began to read what it shows (now, in GET /api/access); what happened from then on is sent first. Not
    to a stream that is back (the browser asks with the id it was given): its page reads everything again."""
    from .. import access
    profile, w = users.profile_id(), users.current()
    q, stop = events.stream(sent_to(profile, w.user["id"] if w else None), 0 if request.headers.get("last-event-id") else since)
    token = request.cookies.get(access.COOKIE)

    def still_in() -> bool:
        """The session the stream was opened with still stands (not signed out, disabled, or taken out of the space)."""
        now = access.resolve(token)
        return w is None or bool(now and now.user["id"] == w.user["id"] and now.profile["id"] == profile)

    async def lines():
        checked = time.monotonic()
        try:
            yield f"id: 1\ndata: {json.dumps({'name': 'hello', 'profile': profile})}\n\n"
            while not await request.is_disconnected():
                if time.monotonic() - checked > KEEPALIVE_S:
                    checked = time.monotonic()
                    if not await asyncio.to_thread(still_in):
                        return
                try:
                    e = await asyncio.wait_for(q.get(), KEEPALIVE_S)
                except TimeoutError:
                    yield ": still here\n\n"
                    continue
                yield f"data: {json.dumps({'name': e.name, 'profile': e.profile, 'data': e.data, 'at': e.at, 'origin': e.origin}, default=str)}\n\n"
        finally:
            stop()

    return StreamingResponse(lines(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})  # nginx: passed on as it comes
