"""Merging videos (app/merging.py)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import db, may, merging, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone, may.adds])


class Part(BaseModel):
    id: int                     # a video of the gallery
    start: float | None = None  # seconds, the first frame used (None: its first)
    end: float | None = None    # seconds, the last frame used (None: its last)


class MergeIn(BaseModel):
    parts: list[Part]   # in the order they follow each other
    fit: str = "crop"   # a video of another size than the first: crop (filled and cut) or bars (whole, with black bars)


@router.post("/api/images/merge", response_model=S.BackInGallery)
def merge(body: MergeIn):
    """These videos one after another as a new video in the gallery. The videos merged stay as they are."""
    try:
        return {"id": merging.merge(db.connect(), users.profile_id(), [(p.id, p.start, p.end) for p in body.parts], body.fit)}
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
