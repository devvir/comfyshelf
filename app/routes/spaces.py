"""Moving creations to another space of yours (app/spaces.py)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import context, db, may, spaces, users

router = APIRouter(dependencies=[may.anyone])


class SpaceMoveIn(BaseModel):
    ids: list[int]   # images and videos of the space you are in
    to: int          # the space they go to: one of yours (access's profiles that say `adds`), not the one you are in


class SpaceSkipped(BaseModel):
    why: str
    count: int


class SpaceMoved(BaseModel):
    moved: int
    skipped: list[SpaceSkipped] = []   # those left where they were, by reason


@router.post("/api/spaces/move", response_model=SpaceMoved, dependencies=[may.member, may.adds])
def move(body: SpaceMoveIn):
    try:
        got = spaces.move(db.connect(), context.settings, users.current(), body.ids, body.to)
    except spaces.Refused:
        raise HTTPException(403, "You cannot move things to that space.") from None
    return {"moved": got["moved"], "skipped": [{"why": w, "count": n} for w, n in got["skipped"].items()]}
