"""Automatic enhancement (gear > Auto enhance): how many recent images the minimums let through, and the
side panel's Enhance anyway."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import auto, comfy, context, db, may
from ..generate import GenError

from .. import schemas as S

from .images import own_ids

router = APIRouter(dependencies=[may.anyone])


class IdsIn(BaseModel):
    image_ids: list[int]


@router.get("/api/auto/preview", response_model=S.AutoPreview)
def preview():
    return auto.preview(db.connect())


@router.post("/api/auto/run", response_model=S.AutoSent, dependencies=[may.adds])
def run(body: IdsIn):
    """Queue these images' automatic enhancement now, whatever was decided."""
    try:
        c = db.connect()
        return auto.send(c, own_ids(c, body.image_ids), context.comfy_client, by_hand=True)  # this space's images only
    except (GenError, comfy.ComfyError) as e:
        raise HTTPException(400, str(e))
