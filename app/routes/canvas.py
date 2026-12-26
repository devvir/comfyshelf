"""The canvas: ComfyUI's nodes and workflows, edited in ComfyShelf and run on the engine."""
from __future__ import annotations

import json
import threading
import time
import urllib.parse
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from .. import canvas, canvas_template, comfy, comfymeta, context, db, engine_files, jobqueue, may, saved, squeeze, users, workflow
from .. import graph as graph_mod
from ..attributes import creation
from .. import schemas as S
from ..states import JOB

router = APIRouter(dependencies=[may.anyone])


def _comfy(fn):
    try:
        return fn()
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e)) from None


def _defs(fresh: bool = False) -> dict:
    return _comfy(lambda: context.comfy_client.object_info(cache_s=0 if fresh else 300))


@router.get("/api/canvas/nodes", response_model=S.CanvasNodes)
def nodes(response: Response, fresh: bool = False):
    """Every node the engine has, with the widgets ComfyUI's page would make for each (in workflow files' order).
    Megabytes that seldom change: the browser keeps them, and is told in a few bytes when they still hold."""
    response.headers["Cache-Control"] = squeeze.KEPT
    every = _defs(fresh)
    return _shown(_own_files(every), every)


def _shown(defs: dict, every: dict) -> dict:
    """Node definitions with the widgets ComfyUI's page would make for each. every: all the engine's nodes."""
    made = canvas.gives(every)
    return {"nodes": defs, "widgets": {k: [{x: w[x] for x in ("name", "input", "prompt", "control_of", "default", "page", "own") if x in w}
                                            for w in canvas.with_own(canvas.widgets(d), d, canvas.own_fields(d, made))] for k, d in defs.items()}}


class TypesIn(BaseModel):
    types: list[str]


@router.post("/api/canvas/nodes/of", response_model=S.CanvasNodes)
def nodes_of(body: TypesIn):
    """The node types a workflow uses, of those the engine has: what the canvas needs to show the workflow, a few
    kilobytes, before the list of every node (GET /api/canvas/nodes) is in."""
    every = _defs()
    return _shown(_own_files({t: every[t] for t in dict.fromkeys(body.types[:2000]) if t in every}), every)


def _own_files(defs: dict) -> dict:
    """The nodes as the request may see them: a node that loads an uploaded file lists the engine's whole input
    folder, every space's files; anyone but root gets their own space's only."""
    w = users.current()
    if not w or w.root:
        return defs
    mine = engine_files.owned(db.connect(), "input", w.profile["id"])
    out = {}
    for k, d in defs.items():
        req = ((d.get("input") or {}).get("required") or {}) if isinstance(d, dict) else {}
        picks = [n for n, spec in req.items() if isinstance(spec, list) and len(spec) > 1 and isinstance(spec[0], list)
                 and isinstance(spec[1], dict) and any(spec[1].get(u) for u in canvas.UPLOADS_OF)]
        if picks:
            d = {**d, "input": {**d["input"], "required": {**req, **{n: [[x for x in req[n][0] if x in mine], *req[n][1:]] for n in picks}}}}
        out[k] = d
    return out


@router.get("/api/canvas/workflows", response_model=list[str])
def workflow_list():
    """The engine's saved workflows (paths in its workflows folder)."""
    return [p for p in _comfy(lambda: context.comfy_client.user_files(saved.folder()))]


@router.get("/api/canvas/workflow", response_model=S.Json)
def workflow_read(path: str):
    if ".." in path.replace("\\", "/").split("/"):  # nothing outside the user's own folder
        raise HTTPException(404, f"The workflow {path} no longer exists.")
    wf = _comfy(lambda: context.comfy_client.user_file(f"{saved.folder()}/{path}"))
    if wf is None:
        raise HTTPException(404, f"The workflow {path} no longer exists.")
    return _as_workflow(wf)


class SaveIn(BaseModel):
    path: str
    workflow: dict[str, Any]


@router.put("/api/canvas/workflow", response_model=S.Ok, dependencies=[may.member])
def workflow_save(body: SaveIn):
    path = body.path.strip().strip("/")
    if not path or ".." in path.split("/"):
        raise HTTPException(400, "Enter a name, such as portraits/mine.")
    if not path.endswith(".json"):
        path += ".json"
    _comfy(lambda: context.comfy_client.put_user_file(f"{saved.folder()}/{path}", body.workflow))
    saved.forget()
    return {"ok": True}


def _name(path: str) -> str:
    path = path.strip().strip("/")
    if not path or ".." in path.split("/"):
        raise HTTPException(400, "Enter a name, such as portraits/mine.")
    return path if path.endswith(".json") else path + ".json"


class MoveIn(BaseModel):
    path: str
    to: str


@router.post("/api/canvas/workflow/move", response_model=S.Ok, dependencies=[may.member])
def workflow_move(body: MoveIn):
    """A saved workflow renamed (or moved into a folder: "portraits/mine"); never over another."""
    src, dest = _name(body.path), _name(body.to)
    if dest in workflow_list():
        raise HTTPException(409, f"A workflow named {dest.removesuffix('.json')} exists.")
    _comfy(lambda: context.comfy_client.move_user_file(f"{saved.folder()}/{src}", f"{saved.folder()}/{dest}"))
    saved.forget()
    return {"ok": True}


@router.delete("/api/canvas/workflow", response_model=S.Ok, dependencies=[may.member])
def workflow_delete(path: str):
    _comfy(lambda: context.comfy_client.delete_user_file(f"{saved.folder()}/{_name(path)}"))
    saved.forget()
    return {"ok": True}


def _as_workflow(data: dict, values: dict | None = None) -> dict:
    """A workflow file as it is, or one laid out for a job (the API format) given instead. Its output nodes say
    nothing of where ComfyShelf filed things; given values (an image's), they have its attributes given at creation."""
    defs = _defs().get
    try:
        if isinstance(data.get("nodes"), list):
            return canvas.file_outputs(data, defs, values)
        # a job: as the template it was made from, with its values (a few boxes), when one makes it; else every node laid out
        return canvas.file_outputs(canvas_template.of_job(data, defs) or canvas.to_workflow(data, defs), defs, values)
    except canvas.CanvasError as e:
        raise HTTPException(422, str(e)) from None


@router.get("/api/canvas/image/{iid}", response_model=S.Json)
def from_image(iid: int):
    """The workflow an image was made with: the canvas saved in it, else its job laid out."""
    r = db.connect().execute(f"SELECT path, graph_json FROM images"
                             f" WHERE id=? AND profile = {users.profile_id()}", (iid,)).fetchone()
    if not r:
        raise HTTPException(404, "That file is no longer in the library.")
    try:
        _, raw, _, _ = comfymeta.read_png(r["path"])
    except (OSError, comfymeta.ParseError):
        raw = None
    try:
        saved = json.loads(raw) if raw else None
    except ValueError:
        saved = None
    mine = creation.of_image(db.connect(), iid, users.profile_id())
    if isinstance(saved, dict) and saved.get("nodes"):  # an empty canvas says nothing: the job does
        return _as_workflow(saved, mine)
    if not r["graph_json"]:
        raise HTTPException(422, "This file has no workflow.")
    return _as_workflow(json.loads(r["graph_json"]), mine)


class OpenIn(BaseModel):
    data: dict[str, Any]


@router.post("/api/canvas/open", response_model=S.Json)
def open_file(body: OpenIn):
    """A workflow file the page read (a workflow, or a job in the API format)."""
    return _as_workflow(body.data)


class RunIn(BaseModel):
    workflow: dict[str, Any]
    front: bool = False
    after: str | None = None  # the job before this one in a batch: this one goes right behind it
    outputs: list[str] = []   # run only these output nodes (and what they need): the selected ones


@router.post("/api/canvas/run", response_model=S.CanvasStarted, dependencies=[may.adds])
def run(body: RunIn):
    """The workflow as a job on the engine: converted as ComfyUI's page would, checked, then queued (the
    workflow saved in the images it makes)."""
    defs = _defs()
    try:
        job = canvas.to_api(body.workflow, defs.get)
    except canvas.CanvasError as e:
        raise HTTPException(422, str(e)) from None
    whole, job = job, graph_mod.used(job, defs.get, body.outputs or None)  # what no output depends on never runs: not sent, and no error
    unused = [(n.get("_meta") or {}).get("title") or n.get("class_type", "") for k, n in whole.items() if k not in job] if not body.outputs else []
    problems = graph_mod.check(job, defs.get)
    if problems:
        raise HTTPException(422, "; ".join(problems[:5]))
    others = _others_files(job, defs)
    if others:
        raise HTTPException(422, "This workflow loads a file that is not in your space: " + ", ".join(others[:5]) + ". Upload the file again from the node.")
    c = db.connect()
    pid = jobqueue.add(c, job, workflow=body.workflow, front=body.front, after=body.after, task="Canvas")
    given = canvas.output_values(body.workflow)  # its output node's values: its prompt's, and the job's own
    if given:
        creation.queued(c, pid, job, next(iter(given.values())), users.profile_id())
    c.commit()
    jobqueue.queued(c)  # queued: the queue's worker hands it to an engine
    return {"prompt_id": pid, "unused": unused}


def _others_files(job: dict, defs: dict) -> list[str]:
    """The files a job would load from the engine's input folder that the request's space did not put there (the
    engine reads any file it is named, in any folder): none for root, who may load them all."""
    w = users.current()
    if not w or w.root:
        return []
    mine = engine_files.owned(db.connect(), "input", w.profile["id"])
    out = []
    for n in job.values():
        d = defs.get(n.get("class_type")) or {}
        ins = {**((d.get("input") or {}).get("required") or {}), **((d.get("input") or {}).get("optional") or {})}
        for k, v in (n.get("inputs") or {}).items():
            spec = ins.get(k)
            o = spec[1] if isinstance(spec, list) and len(spec) > 1 and isinstance(spec[1], dict) else {}
            if isinstance(v, str) and any(o.get(u) for u in graph_mod.UPLOADS) and v not in mine:
                out.append(v)
    return out


@router.get("/api/canvas/run/{prompt_id}", response_model=S.CanvasRun)
def run_state(prompt_id: str):
    """What each node of a job did so far: done, running (with its steps), its outputs, an error."""
    if not users.sees_job(db.connect(), prompt_id):
        raise HTTPException(404, "That job no longer exists.")
    r = context.monitor.run(prompt_id) or {"done": [], "outputs": {}, "node": None, "error": None, "finished": False}
    row = db.connect().execute("SELECT state FROM queue WHERE id = ?", (prompt_id,)).fetchone()
    if row and row["state"] in (JOB.CANCELLED, JOB.FAILED) and not r["finished"]:  # taken out of the queue before it ran
        r = {**r, "finished": True, "cancelled": True}
    elif row and row["state"] == JOB.DONE and not r["finished"]:  # over before this server watched it: nothing more to follow
        r = {**r, "finished": True}
    live = context.monitor.snapshot(prompt_id).get("task") or {}  # this job's engine's (several cards run several)
    progress = {"value": live["value"], "max": live["max"]} if live.get("prompt_id") == prompt_id and live.get("max") else None
    return {**r, "progress": progress}


@router.get("/api/canvas/view")
def view(filename: str, type: str = "output", subfolder: str = ""):
    """An image a node made (outputs, temporary previews), from the engine."""
    if not _may_view(filename, type, subfolder):
        raise HTTPException(404, "not found")
    q = urllib.parse.urlencode({"filename": filename, "type": type, "subfolder": subfolder})
    code, body, headers = _comfy(lambda: context.comfy_client.get_raw("/view?" + q))
    if code == 404 and type == "output":
        return _filed(subfolder, filename)
    if code == 404 and type == "input":  # removed after its job (input_folder.py): shown from the file it came from
        from .. import input_folder
        src = input_folder._source(db.connect(), engine_files.path(filename, subfolder))
        if src:
            return FileResponse(src, headers={"Cache-Control": "max-age=3600"})
    if code != 200:
        raise HTTPException(code, "not found")
    kind = (headers.get("Content-Type") or "image/png").split(";")[0].strip().lower()
    if not (kind.startswith(("image/", "video/", "audio/")) and kind != "image/svg+xml"):
        kind = "application/octet-stream"  # nothing the browser would run as a page of ComfyShelf's
    return Response(body, media_type=kind, headers={"Cache-Control": "max-age=3600"})


def _may_view(filename: str, type: str, subfolder: str) -> bool:
    """root: any of the engine's files. Others: what their space put there or made (engine_files.py), the outputs under
    their space's own folder, and what the job running in their space has made so far."""
    w = users.current()
    if not w or w.root:
        return True
    if ".." in subfolder.replace("\\", "/").split("/") or "/" in filename or "\\" in filename or filename.rstrip().endswith("]"):
        return False  # a path that climbs out of its folder, or a name that says another folder: never a user's own
    c, name = db.connect(), engine_files.path(filename, subfolder)
    if type == "output" and (subfolder.strip("/") + "/").startswith(w.profile["slug"] + "/"):
        return True
    if engine_files.owns(c, type, name, w.profile["id"]):
        return True
    run = jobqueue.running(c)
    if run and run["profile"] == w.profile["id"]:
        made = engine_files.of_outputs((context.monitor.run(run["id"]) or {}).get("outputs") or {})
        return name in made.get(type, set())
    return False


def _filed(subfolder: str, filename: str) -> FileResponse:
    """An output already filed away from the staging folder (the watch files new images within seconds): the
    image it became, wherever it is now, if the user may see it."""
    from .images import _file
    staged = str(context.settings.staging_dir / subfolder / filename)
    r = db.connect().execute("SELECT image_id FROM moves WHERE src=? ORDER BY at DESC LIMIT 1", (staged,)).fetchone()
    if not r:
        raise HTTPException(404, "not found")
    return FileResponse(_file(r["image_id"])[0], headers={"Cache-Control": "max-age=3600"})


@router.post("/api/canvas/upload", response_model=S.CanvasUploaded, dependencies=[may.adds])
async def upload(request: Request, name: str):
    """A file (the request's body) into the engine's input folder, for a node that loads one; a name taken
    by another file gets a new one."""
    data = await request.body()
    if not data:
        raise HTTPException(400, "The file is empty.")
    safe = name.replace("\\", "/").split("/")[-1].strip() or "upload.png"
    mime = request.headers.get("content-type") or "application/octet-stream"
    stored = _comfy(lambda: context.comfy_client.upload(data, safe, mime, overwrite=False))
    c = db.connect()
    engine_files.record(c, "input", [stored], users.profile_id())
    c.commit()
    return {"name": stored}


# ---------------------------------------------------------------- ComfyUI's workflow templates (the engine has them)
@router.get("/api/canvas/templates", response_model=S.Json)
def templates():
    """The templates' index: groups of templates (name, title, description, media...), as the engine serves it,
    with the packs' own (by pack: names), and ours (local: ComfyShelf's and yours, app/templates.py)."""
    from .. import templates as local
    index, packs = _engine_templates()
    return {"core": index, "packs": packs, "local": local.index()}


_TEMPLATES: dict = {"at": 0.0, "index": [], "packs": {}, "asking": False}
_TEMPLATES_FOR = 300  # seconds the engine's own list is good for


def _engine_templates() -> tuple[list, dict]:
    """ComfyUI's own templates and its packs', as the engine last said them. Never waited for once said: the list
    changes with a build, and an engine at work can take longer to answer than a request may wait. Asked again
    behind the scenes when it is old. Never said (ComfyShelf just started): waited for briefly, then ours alone."""
    def ask(timeout: float | None = None) -> None:
        try:
            code, body, _ = context.comfy_client.get_raw("/templates/index.json", timeout=timeout)
            index = json.loads(body) if code == 200 else []
            packs = context.comfy_client._req("GET", "/api/workflow_templates", timeout=timeout) or {}
            _TEMPLATES.update(at=time.time(), index=index if isinstance(index, list) else [], packs=packs if isinstance(packs, dict) else {})
        except (comfy.ComfyError, ValueError):
            pass  # the engine down: what it said before, or ours alone
        finally:
            _TEMPLATES["asking"] = False
    if not _TEMPLATES["at"] and not _TEMPLATES["asking"]:
        _TEMPLATES["asking"] = True
        ask(timeout=2)
        if not _TEMPLATES["at"]:  # not in the time a request may wait: with patience, for the next one
            _TEMPLATES["asking"] = True
            threading.Thread(target=ask, args=(comfy.PATIENT_S,), daemon=True, name="engine-templates").start()
    elif time.time() - _TEMPLATES["at"] > _TEMPLATES_FOR and not _TEMPLATES["asking"]:
        _TEMPLATES["asking"] = True
        threading.Thread(target=ask, args=(comfy.PATIENT_S,), daemon=True, name="engine-templates").start()
    return _TEMPLATES["index"], _TEMPLATES["packs"]


def _template_path(path: str) -> str:
    """A template's file at the engine: a core one (name.json, a thumbnail) or a pack's (pack/name.json)."""
    if not path or ".." in path or path.startswith("/"):
        raise HTTPException(400, "a template")
    pack, _, name = path.partition("/")
    return ("/templates/" + urllib.parse.quote(path)) if not name else f"/api/workflow_templates/{urllib.parse.quote(pack)}/{urllib.parse.quote(name)}"


class TemplateIn(BaseModel):
    name: str
    description: str = ""
    workflow: dict


@router.post("/api/canvas/templates", response_model=S.Json, dependencies=[may.member])
def template_save(body: TemplateIn):
    """The workflow kept as one of your templates. The templates are everyone's on this machine: only root replaces
    one of the same name."""
    from .. import templates as local
    w = users.current()
    try:
        return {"path": local.save(body.name, body.workflow, body.description, replace=w is None or w.root)}
    except local.Taken as e:
        raise HTTPException(409, str(e)) from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.get("/api/canvas/template")
def template_file(path: str, whole: bool = False):
    """A template's workflow (name.json) or its thumbnail. whole: one that takes several pictures, with a loader for the most
    it takes, so a copy of it can be given as many."""
    from .. import templates as local
    if path.startswith("local:"):
        f = local.file(path)
        if not f:
            raise HTTPException(404, "That template no longer exists.")
        if f.suffix != ".json":
            return FileResponse(f, headers={"Cache-Control": "no-cache"})
        body, headers, cache = f.read_bytes(), {"Content-Type": "application/json"}, "no-cache"
        shelf = (json.loads(body).get("extra") or {}).get("shelf") or {} if whole else {}
        if shelf.get("spec") and shelf.get("together"):
            from tools import templates as builder
            body = json.dumps(builder.build(shelf["spec"], _defs().get, pictures=shelf["together"]["max"])[1]).encode()
    else:
        code, body, headers = _comfy(lambda: context.comfy_client.get_raw(_template_path(path)))
        if code != 200:
            raise HTTPException(404, "That template no longer exists.")
        cache = "max-age=3600"
    if path.endswith(".json"):
        body = _quieted(body)
    return Response(body, media_type=headers.get("Content-Type", "application/octet-stream"), headers={"Cache-Control": cache})


def _quieted(body: bytes) -> bytes:
    """A template's workflow with the seeds of samplers that add no noise at 0, fixed (workflow.quiet_idle_seeds)."""
    try:
        w = json.loads(body)
    except ValueError:
        return body
    return json.dumps(workflow.quiet_idle_seeds(w)).encode() if isinstance(w, dict) else body
