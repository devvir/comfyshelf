"""The events of the space a page shows, as they happen (app/events.py), as a stream the page listens to."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from .. import events, users

router = APIRouter()
KEEPALIVE_S = 15  # a comment line this often: proxies and phones keep an idle stream open


def sent_to(profile: int, user: int | None):
    """Which events a page of this space and user is sent: the space's own and everyone's; one meant for a user
    (a download), that user's only."""
    return lambda e: (e.profile is None or e.profile == profile) and e.data.get("user") in (None, user)


@router.get("/api/events")
async def stream(request: Request):
    """Server-sent events: each `event: <name>` with `data: {"profile", "data", "at"}`; the space's own, and
    everyone's (profile null). A page that loses the stream gets `event: hello` again when it is back, and should
    read again what it shows (what happened meanwhile was not kept for it)."""
    profile, w = users.profile_id(), users.current()
    q, stop = events.stream(sent_to(profile, w.user["id"] if w else None))

    async def lines():
        try:
            yield f"event: hello\ndata: {json.dumps({'profile': profile})}\n\n"
            while not await request.is_disconnected():
                try:
                    e = await asyncio.wait_for(q.get(), KEEPALIVE_S)
                except TimeoutError:
                    yield ": still here\n\n"
                    continue
                yield f"event: {e.name}\ndata: {json.dumps({'profile': e.profile, 'data': e.data, 'at': e.at}, default=str)}\n\n"
        finally:
            stop()

    return StreamingResponse(lines(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})  # nginx: passed on as it comes
