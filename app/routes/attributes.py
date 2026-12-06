"""Image attributes (app/attributes): what an image can have, of which type, and where each shows."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import attributes, db
from .. import schemas as S

router = APIRouter()


@router.get("/api/attributes", response_model=S.Attributes)
def overview():
    """Every attribute (in module order), every type, and the modules that define them."""
    return {"attributes": [a.to_json() for a in attributes.all()],
            "types": [{"id": t.id, "label": t.label, "value": t.value, "ranged": t.ranged, "needs": list(t.needs)} for t in attributes.all_types().values()],
            "modules": [{"id": m.id, "label": m.label, "builtin": m.builtin, "attributes": [a.id for a in m.attributes]} for m in attributes.all_modules()]}


class ValuesIn(BaseModel):
    prompts: list[str] = []     # prompt hashes: every image of each (an attribute set on the prompt)
    images: list[int] = []      # images: their own (over their prompt's, for one set on the prompt)
    jobs: list[str] = []        # queued jobs: their prompts'
    value: Any = None           # the value (a list, for an attribute with many)
    inherit: bool = False       # images: theirs removed, their prompt's again


@router.put("/api/attributes/{id}/values", response_model=S.Ok)
def set_values(id: str, body: ValuesIn):
    """An attribute given to prompts, jobs' prompts or images (by its module's code)."""
    a = attributes.get(id)
    if not a or not a.hooks.set:
        raise HTTPException(404, "no such attribute to set")
    if not body.prompts and not body.images and not body.jobs:
        raise HTTPException(400, "prompts, jobs or images")
    if (body.prompts or body.jobs) and not a.on_prompt:
        raise HTTPException(400, f"{a.label} is given to images, not to prompts")
    a.hooks.set(a, db.connect(), {"prompts": body.prompts, "images": body.images, "jobs": body.jobs}, body.value, body.inherit)
    return {"ok": True}
