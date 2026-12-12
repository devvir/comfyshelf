"""Collections and tags (labels.py): what there is, and forgetting collections nothing uses. Setting them is an
attribute's (routes/attributes.py)."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from .. import db, labels, may, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/labels", response_model=S.Labels)
def overview():
    """Every tag (newest use first, with counts) and every collection (with counts), as the images have them."""
    return labels.overview(db.connect())


class ForgetIn(BaseModel):
    names: list[str]


@router.post("/api/labels/collections/forget", response_model=S.Forgotten, dependencies=[may.adds])
def forget_collections(body: ForgetIn):
    """Collections nothing uses any more, gone from the prompts filed under them (one used since stays)."""
    return {"forgotten": labels.forget(db.connect(), users.profile_id(), body.names)}
