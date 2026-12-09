"""The events of the space a page shows, as they happen (app/events.py), as a stream the page listens to."""
from __future__ import annotations

import asyncio
import json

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
async def stream(request: Request):
    """Server-sent events, one `data:` line each: {"name", "profile", "data", "at", "origin"}; the space's own, and
    everyone's (profile null). The first is {"name": "hello"}: a page that lost the stream gets it again when it is
    back, and should read again what it shows (what happened meanwhile was not kept for it)."""
    profile, w = users.profile_id(), users.current()
    q, stop = events.stream(sent_to(profile, w.user["id"] if w else None))

    async def lines():
        try:
            yield f"data: {json.dumps({'name': 'hello', 'profile': profile})}\n\n"
            while not await request.is_disconnected():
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
