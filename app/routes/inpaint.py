"""Inpaint (the Enhance menu): an image's inpaint workflow, for the canvas (app/inpaint.py)."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from .. import comfy, context, db, engine_files, inpaint, may, users
from .. import schemas as S
from ..attributes import creation
from ..generate import GenError
from ..states import IMG
from .canvas import _as_workflow

router = APIRouter(dependencies=[may.anyone, may.adds])


@router.get("/api/canvas/inpaint/{iid}", response_model=S.Json)
def inpaint_workflow(iid: int):
    """The image's inpaint workflow, laid out for the canvas, with the image uploaded to ComfyUI's input folder."""
    c = db.connect()
    r = c.execute(f"SELECT path, sha256, graph_json FROM images WHERE id=? AND missing != {IMG.QUEUED}"
                  f" AND profile = {users.profile_id()}", (iid,)).fetchone()
    if not r:
        raise HTTPException(404, "That image no longer exists.")
    if not r["graph_json"]:
        raise HTTPException(422, "This image has no ComfyUI workflow.")
    path = Path(r["path"])
    if not path.exists():
        raise HTTPException(404, "The image file was not found. Rescan the library.")
    name = inpaint.upload_name(r["sha256"], path)
    try:
        api = inpaint.graph(json.loads(r["graph_json"]), name)
        uploaded = context.comfy_client.upload_image(path, name)
    except GenError as e:
        raise HTTPException(422, str(e)) from None
    except comfy.ComfyError as e:
        raise HTTPException(503, str(e)) from None
    engine_files.record(c, "input", [uploaded], users.profile_id(), source=str(path))
    c.commit()
    for n in api.values():
        if n["class_type"] == "LoadImage" and n["inputs"].get("image") == name:
            n["inputs"]["image"] = uploaded
    return _as_workflow(api, creation.of_image(c, iid, users.profile_id()))
