"""Files of one's own added to the gallery (app/adding.py): the request's body is the file."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from .. import adding, context, may, users
from .. import schemas as S

router = APIRouter(dependencies=[may.member])


@router.post("/api/images/add", response_model=S.Ok, dependencies=[may.adds])
async def add(request: Request, name: str, collection: str | None = None):
    """A picture or a video into the space the user is in. It shows in the gallery once it is read, like a new result."""
    data = await request.body()
    try:
        w = users.current()
        adding.add(context.settings.scan_dirs[0], w.profile["slug"] if w else users.own_slug(users.ROOT), name, data, collection)
    except adding.NotAdded as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True}
