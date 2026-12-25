"""Convert to video, in a picture's menu: the model families that make a video from a picture, and the user's own saved
workflows that do. Which are shown, and in what order, is each user's setting (convert.menu.families)."""
from __future__ import annotations

from fastapi import APIRouter

from .. import comfy, context, converting, db, families, may, saved
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])
KIND = "i2v"


@router.get("/api/convert/families", response_model=list[S.VideoMenuEntry])
def video_families():
    """Every family with a template that makes a video from a picture. No engine is asked."""
    return [{"key": f, "label": families.label(f), "workflow": f"{converting.KIND}{KIND}{converting.FAMILY}{f}"} for f in converting.families_of(KIND, db.connect())]


@router.get("/api/convert/custom", response_model=list[S.VideoMenuEntry])
def custom():
    """The user's saved workflows that make a video from a picture. None while the engine that knows their nodes is away."""
    try:
        defs = context.comfy_client.object_info(cache_s=300).get
        return [{"key": w["path"], "label": w["title"], "workflow": converting.TEMPLATE + w["path"]} for w in saved.every(db.connect(), defs) if w["kind"] == KIND]
    except comfy.ComfyError:
        return []
