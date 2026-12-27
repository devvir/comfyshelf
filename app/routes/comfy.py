"""ComfyUI: new tasks from images or tasks, the queue, cancelling, and the live preview."""
from __future__ import annotations

from typing import Any, Literal

import time

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import comfy, comfymeta, context, db, enhance, forecast, generate, jobqueue, jobs, live, may, orders, shelf, users
from ..orders import new_task

from .. import schemas as S
from ..traits import user
from ..states import ACTIVE, JOB, sql_in

router = APIRouter(dependencies=[may.anyone])


class LoraIn(BaseModel):
    name: str
    strength: float = Field(1.0, ge=-10, le=10)
    clip: float | None = Field(None, ge=-10, le=10)


class GenIn(BaseModel):
    image_id: int | None = None
    image_ids: list[int] | None = None  # a batch: each image keeps its own prompt and size (and what isn't set for all)
    task_ids: list[str] | None = None   # a batch of ComfyUI jobs (the Queue tab's selection), the same way
    task_id: str | None = None  # a ComfyUI task (e.g. the running one) instead of an image
    blank: bool = False         # from nothing: a plain workflow (a prompt brought from elsewhere)
    model: str | None = None
    workflow: str | None = None  # "own" (the image's) or a shelf workflow of the model's family
    prompt: dict[str, str | None] | None = None  # positive | g, l; negative (a batch: the fields set for all)
    prompt_add: dict[str, dict[str, str]] | None = None  # a batch: {field: {before, after}}, around each image's own
    size: list[int] | None = None
    settings: dict[str, float | int | str | None] = {}  # cfg, steps, sampler, scheduler, guidance, shift
    loras: list[LoraIn] | None = None  # the workflow's LoRAs made these (None: as they are)
    loras_mode: Literal["set", "add"] = "set"  # a batch: add puts them on top of each image's own
    enhance: list[Literal["face", "hands", "people", "textures", "upscale"]] = []  # Then enhance: these steps after the generation, in the same job
    sound: str | None = None    # the sound file given to a workflow that takes one (its id, /api/sounds)
    owner: str | None = None    # an extension the pictures are made for: they are its own (app/owned.py), not the gallery's
    seed_mode: str = "list"     # same | random | list
    seed_spec: str = ""
    count: int = 10
    front: bool = False
    attributes: dict[str, Any] | None = None  # what its images get, by attribute id (app/attributes/creation.py)


def _asked(c, body: GenIn) -> tuple[list, dict]:
    """A form's request as the orders take it: the sources (orders/new_task.py), and what is asked of each."""
    rest = body.model_dump(exclude={"front", "image_ids", "task_ids", "image_id", "task_id", "blank"})
    if rest.get("owner"):
        from .. import extensions
        if rest["owner"] not in {x.id for x in extensions.known()}:
            raise HTTPException(404, "There is no such extension.")
    if body.image_ids or body.task_ids:  # a batch, without the jobs of other spaces
        return [*users.own_jobs(c, body.task_ids or []), *(body.image_ids or [])], rest
    return [{"image_id": body.image_id, "task_id": body.task_id, "blank": body.blank}], rest


class TaskIn(BaseModel):
    prompt_id: str


def _errors(fn):
    try:
        return fn()
    except (generate.GenError, comfymeta.ParseError, ValueError) as e:
        raise HTTPException(400, str(e))
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))


class FileIn(BaseModel):
    family: str
    name: str      # the workflow
    node: str
    key: str
    use: str       # one of your files


class LoraFileIn(BaseModel):
    wanted: str
    use: str | None = None  # None: forget


@router.get("/api/workflows", response_model=S.WorkflowsOverview)
def workflows_overview():
    """The Workflows tab: every family's workflows, the files they need, the optional LoRAs."""
    return _errors(lambda: shelf.overview(db.connect(), context.comfy_client, context.shelf))


@router.put("/api/workflows/file", response_model=S.Ok, dependencies=[may.root])
def workflow_file(body: FileIn):
    """A workflow should use this file of yours (written into the workflow file)."""
    return _errors(lambda: (shelf.fix_file(context.shelf, body.family, body.name, body.node, body.key, body.use), {"ok": True})[1])


@router.put("/api/workflows/lora", response_model=S.Ok, dependencies=[may.root])
def lora_file(body: LoraFileIn):
    """A family's optional LoRA is this file of yours."""
    shelf.set_lora_file(db.connect(), body.wanted, body.use)
    return {"ok": True}


class ShelveIn(BaseModel):
    path: str      # in ComfyUI's workflows folder
    family: str


class FamilyIn(BaseModel):
    file: str
    family: str | None = None  # None: back to automatic; "none": not a model


@router.get("/api/workflows/files", response_model=list[S.WorkflowFile])
def workflow_files():
    """The .json files in ComfyUI's workflows folder (outside the shelf), each with its family, to open one. That folder
    holds root's own saved workflows (prompts and all): nobody else is shown them."""
    return shelf.user_workflows(context.shelf) if users.is_root() else []


@router.put("/api/workflows/shelve", response_model=S.Shelved, dependencies=[may.root])
def shelve(body: ShelveIn):
    """Copy an opened workflow into the shelf, as one of its family's workflows."""
    return _errors(lambda: {"name": shelf.add_to_shelf(context.shelf, body.path, body.family)})


@router.put("/api/models/family", response_model=S.Ok, dependencies=[may.root])
def model_family(body: FamilyIn):
    """Say which family a model or LoRA file is (or that it's not a model)."""
    user.set_family(db.connect(), body.file, body.family)
    return {"ok": True}


@router.get("/api/comfy/options", response_model=S.ComfyOptions)
def comfy_options():
    """ComfyUI's checkpoints, samplers and schedulers (the settings window lists them)."""
    return _errors(lambda: context.comfy_client.options())


@router.get("/api/comfy/task/{prompt_id}", response_model=S.TaskDetail)
def comfy_task(prompt_id: str):
    """A ComfyUI task's settings and prompts (the side panel's view of the running task)."""
    def run():
        c = db.connect()
        g = jobqueue.graph_of(c, prompt_id) if users.sees_job(c, prompt_id) else None  # another space's job: as if not there
        if not g:
            raise generate.GenError("That job is no longer in the queue.")
        row = c.execute("SELECT * FROM queue WHERE id = ?", (prompt_id,)).fetchone()
        from .. import facts
        try:
            m = comfymeta.parse_graph(g)
        except comfymeta.ParseError:
            # a job that makes nothing (Inspect: it looks at pictures): what it does and what it is about, in the
            # place of the model and prompt it does not have. (It answered an error, shown and asked again in turns.)
            from ..inspection import jobs as inspecting
            seen = context.monitor.run(prompt_id) if context.monitor else None  # as far as it got: the node at work, what was answered
            return {**live.summary(c, g), "state": row["state"] if row else None, "image_id": None,
                    "task": (row["task"] if row else None) or "A job", "inspect": inspecting.detail(c, prompt_id, seen)}
        return {**live.summary(c, g), "facts": facts.of(g), "positive": m["positive"], "negative": m["negative"], "denoise": m["denoise"],
                "family_label": shelf.families.label(m["family"]), "state": row["state"] if row else None,
                "image_id": jobqueue.image_of(c, row, g) if row else None, "task": row["task"] if row else None}
    return _errors(run)


@router.get("/api/gen/template", response_model=S.GenTemplate)
def gen_template(image: int | None = None, prompt: str | None = None, task: str | None = None, model: str = "", workflow: str = "",
                 shelf_first: bool = False, blank: bool = False, origin: str = ""):
    """What a new task starts from: an image, the newest image of a prompt / alias group, or a ComfyUI task;
    with model (and workflow), another model and the workflow it uses. origin: the workflow the window first opened
    with (the answer's own), which keeps the window to its kind and, for a template, its family."""
    def run():
        c = db.connect()
        row = new_task.source(c, image, prompt, task, blank)
        first = row.get("model") if isinstance(row, dict) else None  # a blank task where the engine has no checkpoint
        return generate.template_info(c, row, context.comfy_client, context.shelf, model or first or None, workflow or None, shelf_first,
                                      origin or None)
    return _errors(run)


def _asks(c, graph: dict) -> dict | None:
    """What a job asks of the machine (forecast.py), told from what the engine said before."""
    client = context.comfy_client
    return forecast.of(c, graph, client.models_dir, shelf.model_files(client.known(generate.LISTS)))


@router.post("/api/gen/plan", response_model=S.GenPlan)
def gen_plan(body: GenIn):
    """What Queue would do: how many jobs are new, and how many exist (kept or trashed) or are queued already."""
    def run():
        c = db.connect()
        w = new_task.worked(c, *_asked(c, body))
        counts = {k: w[k] for k in ("send", "exist", "trashed", "queued")}
        first = next((p["send"][0]["graph"] for _, p in w["plans"] if p["send"]), None)  # a batch's jobs load the same models
        counts["memory"] = _asks(c, first) if first else None
        if body.image_ids or body.task_ids:
            return {**counts, "seeds": [], "exist_seeds": [], "edits": [], "images": len(w["plans"]), "failed": w["failed"], "reasons": w["reasons"]}
        row, p = w["plans"][0]
        return {**counts, "seeds": [j["seed"] for j in p["send"][:30]], "exist_seeds": p["exist"][:30], "edits": p["edits"],
                "prompt_now": generate.prompt_now(c, row, p["send"][0]["graph"]) if p["send"] else None}
    return _errors(run)


@router.post("/api/gen/common", response_model=S.GenCommon)
def gen_common(body: GenIn):
    """What a batch's images have in common (each field's value, or None where they differ), as they would be with
    the model and workflow given for all."""
    return _errors(lambda: generate.common(db.connect(), {**body.model_dump(), "task_ids": users.own_jobs(db.connect(), body.task_ids or [])}, context.comfy_client, context.shelf))


@router.post("/api/gen/submit", response_model=S.Queued, dependencies=[may.adds])
def gen_submit(body: GenIn):
    """Queue the new jobs of a form. Pressed while the same check is under way, it takes that check's jobs."""
    def run():
        c = db.connect()
        return orders.ask(c, "new_task", *_asked(c, body), body.front)
    return _errors(run)


class EnhanceIn(BaseModel):
    image_ids: list[int]
    kind: str                   # face | textures | all
    seed: int | None = None     # None (and always in a batch): each image's own
    model: str | None = None    # a checkpoint for every image ("": each image's own); None: the setting
    steps: dict[str, dict] = {} # per step: denoise, add (words added to the prompt); face, hands, people: detector; textures, upscale: scale, upscaler
    upscale: bool = False       # upscaling on top of the enhancement (steps.upscale: its scale and model)
    sampling: dict[str, Any] | None = None  # sampler_name, scheduler, steps, cfg: each set, or None for each image's own; left out: the settings'
    front: bool = False
    keep_original: bool = False  # the original stays in the gallery too (an artifact of the result either way)


@router.get("/api/enhance/{kind}", response_model=S.EnhanceInfo)
def enhance_info(kind: str, image: int):
    """The Enhance window: the defaults, and what ComfyUI lacks for it (with links)."""
    def run():
        c = db.connect()
        return enhance.info(c, generate.template_row(c, image), kind, context.comfy_client)
    return _errors(run)


@router.post("/api/enhance/plan", response_model=S.Planned)
def enhance_plan(body: EnhanceIn):
    """What the first of these images' jobs asks of the machine (the others load the same models, or their own)."""
    def run():
        c = db.connect()
        try:
            graph = enhance.first(c, body.image_ids, body.kind, body.model_dump(exclude={"image_ids", "kind"}), context.comfy_client.known(generate.LISTS))
        except (generate.GenError, comfymeta.ParseError, ValueError):  # it cannot be queued as it is: the window says why
            graph = None
        return {"memory": _asks(c, graph) if graph else None}
    return _errors(run)


@router.post("/api/enhance", response_model=S.Queued, dependencies=[may.adds])
def enhance_submit(body: EnhanceIn):
    def run():
        c = db.connect()
        return orders.ask(c, "enhance", body.image_ids, {**body.model_dump(exclude={"image_ids", "front"}), **({"seed": None} if len(body.image_ids) > 1 else {})}, body.front)
    return _errors(run)


@router.get("/api/comfy/status", response_model=S.ComfyStatus)
def comfy_status(job: str = ""):
    """ComfyUI's queue, our tasks in it, and the running (or last) task for the live preview.
    job: with several jobs running (several cards), the one the preview is of; without it, the first."""
    client, c = context.comfy_client, db.connect()
    try:
        r = generate.refresh(c)
        r["adding"] = orders.left(c, None if (me := users.current()) is None or me.root else me.profile["id"])
        r["running_ids"] = [p for p in r["running_ids"] if users.sees_job(c, p)]  # with several engines: this space's (root's: all)
        r["running_id"] = job if job in r["running_ids"] else r["running_ids"][0] if r["running_ids"] else None
        task = live.status(c, client, context.monitor, r["running_id"], users.profile_id())
    except comfy.ComfyError as e:
        return {"ok": False, "error": str(e), "starting": e.starting, "url": client.url, "running": 0, "pending": 0, "running_id": None, "running_ids": [], "ours": 0,
                "finished_now": 0, "failed_24h": 0, "task": None, "live": None}
    if r["finished_now"] and not jobs.state["running"]:  # their images: indexed and filed now, not at the next look
        jobs.start(jobs.after_scan(), context.settings, auto=True)
    w = users.current()
    if w and not w.root:  # a user: their own space's jobs, and nothing of anyone else's (not even that the engine is busy)
        P = w.profile["id"]
        n = dict(c.execute(f"SELECT state, COUNT(*) FROM queue WHERE profile = ? AND state IN {sql_in(ACTIVE)} GROUP BY state", (P,)).fetchall())
        failed = c.execute(f"SELECT COUNT(*) FROM queue WHERE profile = ? AND state = '{JOB.FAILED}' AND finished_at > ?", (P, time.time() - 86400)).fetchone()[0]
        r = {**r, "running": n.get(JOB.RUNNING, 0), "pending": n.get(JOB.WAITING, 0), "ours": n.get(JOB.RUNNING, 0) + n.get(JOB.WAITING, 0), "failed_24h": failed, "finished_now": 0,
             "running_id": r["running_id"] if n.get(JOB.RUNNING) else None, "running_ids": r["running_ids"] if n.get(JOB.RUNNING) else []}
    shown = (task.get("task") or {}).get("prompt_id") or r["running_id"]
    if shown and not users.sees_job(c, shown):  # another space's job: nothing of it
        return {"ok": True, "error": None, "url": client.url, **r, "running_id": None, "running_ids": [], "task": None, "live": None}
    return {"ok": True, "error": None, "url": client.url, **r, **task}


@router.post("/api/comfy/interrupt", response_model=S.Ok)
def comfy_interrupt(body: TaskIn):
    if not users.sees_job(db.connect(), body.prompt_id):
        raise HTTPException(403, "That job belongs to another space.")
    # the job's own engine is told, beside this request (jobqueue.cancel): nothing here waits for an engine
    jobqueue.cancel(db.connect(), context.comfy_client, [body.prompt_id], wait=False)
    return {"ok": True}


@router.get("/api/comfy/preview")
def comfy_preview(request: Request, job: str = ""):
    """The latest sampler preview, from the engine's websocket (app/live.py). Of a job of the request's space only.
    job: one of the running jobs (several engines run several); without it, the first the request may see."""
    c = db.connect()
    runs = [r["id"] for r in jobqueue.running_jobs(c) if users.sees_job(c, r["id"])]
    now = job if job in runs else (runs[0] if runs else None)
    if job and job not in runs:  # not running (any more), or another space's: nothing of it
        return Response(status_code=204, headers={"x-refresh-ms": "2000", "Cache-Control": "no-store"})
    if not now:  # nothing of ours runs: a job queued on the engine by something else is root's to see
        other = (context.monitor.snapshot().get("task") or {}).get("prompt_id")
        if other and not users.sees_job(c, other):
            return Response(status_code=204, headers={"x-refresh-ms": "2000", "Cache-Control": "no-store"})
        now = other
    code, body, mime, etag, refresh, job = _errors(lambda: live.preview(context.comfy_client, context.monitor, now, live.is_ours(c, now),
                                                                         live.last_seen(users.profile_id()),
                                                                         bleh=bool(users.current() and users.current().root)))
    if code == 200 and not users.sees_job(db.connect(), job):  # the last job's frame, kept while idle: its space's only
        return Response(status_code=204, headers={"x-refresh-ms": "2000", "Cache-Control": "no-store"})
    h = {"x-refresh-ms": str(refresh), "Cache-Control": "no-store", **({"x-job": job} if job else {})}  # whose frame it is
    if code == 204:
        return Response(status_code=204, headers=h)
    if code != 200:
        raise HTTPException(502, "ComfyUI refused the request.")
    h["ETag"] = etag
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=h)
    return Response(body, media_type=mime, headers=h)
