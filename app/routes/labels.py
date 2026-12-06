"""Collections and tags (labels.py): what there is, and setting them on prompts or, over their prompt's, on images."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import db, labels, users
from .. import schemas as S

router = APIRouter()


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


@router.put("/api/labels", response_model=S.Ok)
def set_labels(body: LabelsIn):
    """Set what's given (a field left out stays as it is)."""
    given = body.model_fields_set
    coll = body.collection if "collection" in given else ...
    tags = body.tags if "tags" in given else ...
    if not body.prompts and not body.images and not body.jobs:
        raise HTTPException(400, "prompts, jobs or images")
    c = db.connect()
    if body.jobs:
        from .. import queue
        body.prompts = sorted({*body.prompts, *queue.prompts_of(c, body.jobs)})
    moved: list[int] = []  # images whose collection changes: moved to it now
    if body.prompts:
        labels.set_prompts(c, body.prompts, coll, tags)
        if coll is not ...:
            moved += [r[0] for r in c.execute(f"""SELECT id FROM images WHERE profile = ? AND prompt_hash IN ({','.join('?' * len(body.prompts))})
                                                 AND {labels.OWN_COLL} IS NULL""", [users.profile_id(), *body.prompts])]
    if body.images:
        inherit = tuple(x for x in body.inherit if x in ("collection", "tags"))
        if coll is not ... and not labels.clean_collection(coll):  # its own collection cleared: its prompt's again
            coll, inherit = ..., (*inherit, "collection")
        shas = [r[0] for r in c.execute(f"SELECT sha256 FROM images WHERE profile = ? AND id IN ({','.join('?' * len(body.images))})", [users.profile_id(), *body.images])]
        labels.set_images(c, shas, coll, tags, inherit)
        if coll is not ... or "collection" in inherit:
            moved += body.images
    c.commit()
    if moved:
        from .. import context, mover, prefs
        mover.move(prefs.sorted_dir(context.settings), context.settings.move_dirs, 0, log=lambda *_: None, ids=moved)
    return {"ok": True}
