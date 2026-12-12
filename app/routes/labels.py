"""Collections and tags (labels.py): what there is, and setting them on prompts or, over their prompt's, on images."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import db, events, labels, may, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/labels", response_model=S.Labels)
def overview():
    """Every tag (newest use first, with counts) and every collection (with counts), as the images have them."""
    return labels.overview(db.connect())


class LabelsIn(BaseModel):
    prompts: list[str] = []     # prompt hashes: their collection and tags
    jobs: list[str] = []        # queued jobs: their prompts' (recorded now if not seen yet)
    images: list[int] = []      # images: their own (over their prompt's)
    collection: str | None = None
    tags: list[str] | None = None
    inherit: list[str] = []     # images: "collection", "tags": back to their prompt's


@router.put("/api/labels", response_model=S.Ok, dependencies=[may.adds])
def set_labels(body: LabelsIn):
    """Set what's given (a field left out stays as it is)."""
    given = body.model_fields_set
    if not body.prompts and not body.images and not body.jobs:
        raise HTTPException(400, "prompts, jobs or images")
    labels.apply(db.connect(), body.prompts, body.images, users.own_jobs(db.connect(), body.jobs), body.collection if "collection" in given else ..., body.tags if "tags" in given else ..., body.inherit)
    if body.prompts or body.images:
        what = [k for k in ("collection", "tags") if k in given or k in body.inherit]
        for w in what:
            events.emit("image.changed", users.profile_id(), ids=body.images, prompts=body.prompts, what=w)
    return {"ok": True}


class ForgetIn(BaseModel):
    names: list[str]


@router.post("/api/labels/collections/forget", response_model=S.Forgotten, dependencies=[may.adds])
def forget_collections(body: ForgetIn):
    """Collections nothing uses any more, gone from the prompts filed under them (one used since stays)."""
    return {"forgotten": labels.forget(db.connect(), users.profile_id(), body.names)}
