"""Trimming a video (app/trimming.py)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import context, db, may, trimming, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone, may.adds])


class TrimIn(BaseModel):
    start: float  # seconds, the first frame kept
    end: float    # seconds, the last frame kept
    keep_original: bool = False  # the video before stays in the gallery too (its artifact either way)


@router.post("/api/images/{iid}/trim", response_model=S.BackInGallery)
def trim(iid: int, body: TrimIn):
    """The part of the video from start to end; the original kept as its artifact, and in the gallery when asked."""
    c = db.connect()
    if not c.execute("SELECT 1 FROM images WHERE id = ? AND profile = ?", (iid, users.profile_id())).fetchone():
        raise HTTPException(404, "That video no longer exists.")
    try:
        return {"id": trimming.trim(c, context.settings, iid, body.start, body.end, body.keep_original)}
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
