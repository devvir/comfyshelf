"""ComfyUI: new tasks from images or tasks, the queue, cancelling, and the live preview."""
from __future__ import annotations

import hashlib

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

from .. import comfy, comfymeta, context, db, generate, jobs

router = APIRouter()


class GenIn(BaseModel):
    image_id: int | None = None
    task_id: str | None = None  # a ComfyUI task (e.g. the running one) instead of an image
    model: str | None = None
    cfg: float | None = None
    steps: int | None = None
    sampler: str | None = None
    scheduler: str | None = None
    dmd2: bool | None = None
    seed_mode: str = "list"     # same | random | list
    seed_spec: str = ""
    count: int = 10
    front: bool = False


class TaskIn(BaseModel):
    prompt_id: str


def _template(c, image=None, prompt=None, task=None):
    if task:
        return generate.task_row(context.comfy_client, task)
    return generate.template_row(c, image, prompt)


def _errors(fn):
    try:
        return fn()
    except (generate.GenError, comfymeta.ParseError, ValueError) as e:
        raise HTTPException(400, str(e))
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))


@router.get("/api/gen/template")
def gen_template(image: int | None = None, prompt: str | None = None, task: str | None = None):
    """Settings a new task starts from: an image, the newest image of a prompt / alias group, or a ComfyUI task."""
    def run():
        c = db.connect()
        info = generate.template_info(_template(c, image, prompt, task), context.comfy_client)
        info["prompt_alias"] = db.prompt_aliases(c).get(info["prompt_hash"])
        return info
    return _errors(run)


@router.post("/api/gen/plan")
def gen_plan(body: GenIn):
    def run():
        c = db.connect()
        p = generate.plan(c, _template(c, image=body.image_id, task=body.task_id), body.model_dump(), context.comfy_client)
        return {"send": len(p["send"]), "seeds": [j["seed"] for j in p["send"][:30]], "exist": len(p["exist"]),
                "exist_seeds": p["exist"][:30], "queued": len(p["queued"]), "edits": p["edits"]}
    return _errors(run)


@router.post("/api/gen/submit")
def gen_submit(body: GenIn):
    def run():
        c = db.connect()
        return generate.submit(c, _template(c, image=body.image_id, task=body.task_id), body.model_dump(), context.comfy_client)
    return _errors(run)


@router.get("/api/comfy/status")
def comfy_status():
    """ComfyUI's queue, and our tasks in it. When some of ours finish, their images get scanned."""
    client = context.comfy_client
    try:
        r = generate.refresh(db.connect(), client)
    except comfy.ComfyError as e:
        return {"ok": False, "error": str(e), "url": client.url}
    if r["finished_now"] and not jobs.state["running"]:
        jobs.start("scan+move" if context.settings.auto_move else "scan", context.settings)
    return {"ok": True, "url": client.url, **r}


@router.post("/api/comfy/interrupt")
def comfy_interrupt(body: TaskIn):
    return _errors(lambda: (context.comfy_client.interrupt(body.prompt_id), {"ok": True})[1])


@router.get("/api/comfy/preview")
def comfy_preview(request: Request):
    """The latest sampler preview, from ComfyUI-bleh's /bleh/last_preview (publish_last_preview must be on)."""
    client = context.comfy_client
    code, body, headers = _errors(lambda: client.get_raw("/bleh/last_preview"))
    if code == 404:
        page, _, _ = _errors(lambda: client.get_raw("/bleh/last_preview.html"))
        if page == 404:
            raise HTTPException(404, "ComfyUI-bleh isn't publishing previews: set publish_last_preview: true "
                                     "in its blehconfig.yaml (in custom_nodes/ComfyUI-bleh) and restart ComfyUI")
        return Response(status_code=204)  # enabled, nothing generated yet
    if code != 200:
        raise HTTPException(502, f"ComfyUI answered {code}")
    etag = '"' + hashlib.sha1(body).hexdigest()[:16] + '"'
    refresh = headers.get("x-bleh-animation-duration") or headers.get("X-Bleh-Animation-Duration") or "5000"
    h = {"ETag": etag, "x-refresh-ms": refresh, "Cache-Control": "no-store"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=h)
    return Response(body, media_type=headers.get("Content-Type") or headers.get("content-type") or "image/webp", headers=h)
