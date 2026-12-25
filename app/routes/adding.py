"""Files of one's own added to the gallery (app/adding.py): the request's body is the file."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from .. import adding, context, db, may, users
from .. import schemas as S
from ..states import IMG

router = APIRouter(dependencies=[may.member])


@router.post("/api/images/add", response_model=S.Added, dependencies=[may.adds])
async def add(request: Request, name: str, collection: str | None = None):
    """A picture or a video into the space the user is in. It shows in the gallery once it is read, like a new result."""
    data = await request.body()
    try:
        w = users.current()
        _, sha = adding.add(context.settings.staging_root, w.profile["slug"] if w else users.own_slug(users.ROOT), name, data, collection)
    except adding.NotAdded as e:
        raise HTTPException(400, str(e)) from None
    return {"sha256": sha}


@router.get("/api/images/added/{sha}", response_model=S.AddedImage)
def added(sha: str):
    """The image an added file became, by the hash its adding answered; null while it is not read yet."""
    r = db.connect().execute(f"SELECT id FROM images WHERE sha256 = ? AND profile = ? AND missing = {IMG.PRESENT} ORDER BY id DESC LIMIT 1",
                             (sha, users.profile_id())).fetchone()
    return {"id": r["id"] if r else None}
