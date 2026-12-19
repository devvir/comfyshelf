"""A template applied to a picture or video of the library (the Enhance menu): the template on the canvas with the
file in its loader, or queued as it is for each file chosen. Which templates apply, and to what: their extra.shelf
(applies_to, menu: app/templates.py)."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import canvas, comfy, context, db, engine_files, inpaint, jobqueue, may, templates, users
from .. import graph as graph_mod
from .. import schemas as S
from ..states import IMG
from .canvas import _as_workflow, _defs

router = APIRouter(dependencies=[may.anyone, may.adds])

LOADERS = {"images": "LoadImage", "videos": "LoadVideo"}  # where a template reads the file it applies to


def _template(path: str) -> tuple[dict, str]:
    """The template's workflow and what it applies to."""
    f = templates.file(path)
    if f is None or not f.is_file():
        raise HTTPException(404, "That template no longer exists.")
    wf = json.loads(f.read_text())
    kind = ((wf.get("extra") or {}).get("shelf") or {}).get("applies_to")
    if kind not in LOADERS:
        raise HTTPException(422, "This template does not work on a picture or a video.")
    return wf, kind


def _with_file(c, wf: dict, kind: str, iid: int) -> dict:
    """The workflow with the file uploaded to the engine and set in its first loader (the top level's)."""
    r = c.execute(f"SELECT path, sha256, kind FROM images WHERE id = ? AND missing != {IMG.QUEUED} AND profile = {users.profile_id()}",
                  (iid,)).fetchone()
    if not r:
        raise HTTPException(404, "That file no longer exists.")
    if r["kind"] != kind:
        raise HTTPException(422, f"This template works on {kind}." if kind == "videos" else "This template works on pictures.")
    path = Path(r["path"])
    if not path.exists():
        raise HTTPException(404, "The file was not found. Rescan the library.")
    loader = next((n for n in wf["nodes"] if n["type"] == LOADERS[kind]), None)
    if loader is None:
        raise HTTPException(422, f"This template has no {LOADERS[kind]} node.")
    try:
        uploaded = context.comfy_client.upload_image(path, inpaint.upload_name(r["sha256"], path))
    except comfy.ComfyError as e:
        raise HTTPException(503, str(e)) from None
    engine_files.record(c, "input", [uploaded], users.profile_id())
    at = next((i for i, w in enumerate(canvas.widgets(_defs().get(loader["type"]) or {})) if w.get("input") in ("file", "image", "video")), 0)
    loader["widgets_values"][at] = uploaded
    return wf


@router.get("/api/apply", response_model=list[S.Applicable])
def applicable():
    """The templates that work on a picture or a video, for the Enhance menu."""
    return [{"path": t["path"], "menu": t["menu"], "applies_to": t["applies_to"]}
            for g in templates.index() for t in g["templates"] if t.get("applies_to") in LOADERS]


@router.get("/api/apply/{iid}", response_model=S.Json)
def on_canvas(iid: int, path: str):
    """The template, for the canvas, with this picture or video in its loader."""
    wf, kind = _template(path)
    c = db.connect()
    out = _as_workflow(_with_file(c, wf, kind, iid))
    c.commit()
    return out


class ApplyIn(BaseModel):
    path: str
    image_ids: list[int]
    front: bool = False


@router.post("/api/apply", response_model=S.Applied)
def queue(body: ApplyIn):
    """The template queued as it is, once for each picture or video chosen (those of another kind are skipped)."""
    defs, c, sent, skipped = _defs(), db.connect(), 0, 0
    after = None
    for iid in body.image_ids:
        wf, kind = _template(body.path)
        try:
            wf = _with_file(c, wf, kind, iid)
            job = graph_mod.used(canvas.to_api(wf, defs.get), defs.get, None)
        except HTTPException as e:
            if e.status_code == 503:
                raise
            skipped += 1
            continue
        except canvas.CanvasError as e:
            raise HTTPException(422, str(e)) from None
        problems = graph_mod.check(job, defs.get)
        if problems:
            raise HTTPException(422, "; ".join(problems[:5]))
        after = jobqueue.add(c, job, workflow=wf, front=body.front, after=after if body.front else None)
        sent += 1
    c.commit()
    jobqueue.queued(c)
    return {"sent": sent, "skipped": skipped}
