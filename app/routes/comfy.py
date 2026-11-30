"""ComfyUI: new tasks from images or tasks, the queue, cancelling, and the live preview."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

from .. import comfy, comfymeta, context, db, generate, jobs, live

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
    """ComfyUI's queue, our tasks in it, and the running (or last) task for the live preview.
    When some of ours finish, their images get scanned."""
    client, c = context.comfy_client, db.connect()
    try:
        r = generate.refresh(c, client)
        task = live.status(c, client, context.monitor, r["running_id"])
    except comfy.ComfyError as e:
        return {"ok": False, "error": str(e), "url": client.url}
    if r["finished_now"] and not jobs.state["running"]:
        jobs.start("scan+move" if context.settings.auto_move else "scan", context.settings)
    return {"ok": True, "url": client.url, **r, **task}


@router.post("/api/comfy/interrupt")
def comfy_interrupt(body: TaskIn):
    return _errors(lambda: (context.comfy_client.interrupt(body.prompt_id), {"ok": True})[1])


@router.get("/api/comfy/preview")
def comfy_preview(request: Request):
    """The latest sampler preview: from ComfyUI's websocket for tasks sent from here, otherwise from
    ComfyUI-bleh's /bleh/last_preview (publish_last_preview must be on)."""
    code, body, mime, etag, refresh = _errors(lambda: live.preview(context.comfy_client, context.monitor))
    h = {"x-refresh-ms": str(refresh), "Cache-Control": "no-store"}
    if code == 404:
        raise HTTPException(404, "No preview for tasks queued in ComfyUI itself without ComfyUI-bleh "
                                 "(publish_last_preview: true in its blehconfig.yaml)")
    if code == 204:
        return Response(status_code=204, headers=h)
    if code != 200:
        raise HTTPException(502, f"ComfyUI answered {code}")
    h["ETag"] = etag
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=h)
    return Response(body, media_type=mime, headers=h)
