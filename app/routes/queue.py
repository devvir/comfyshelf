"""The Queue tab: ComfyShelf's queue (jobqueue.py): moving, pausing, stopping and cancelling jobs, the finished ones."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import comfy, context, db, jobqueue, queue

from .. import schemas as S

router = APIRouter()


class MoveIn(BaseModel):
    ids: list[str]
    to: str                 # top | bottom | up | down | before | after
    ref: str | None = None  # the job to go before/after


class IdsIn(BaseModel):
    ids: list[str]


class NameIn(BaseModel):
    ids: list[str]
    alias: str = ""


def _run(fn):
    try:
        return fn()
    except queue.QueueError as e:
        raise HTTPException(409, str(e))
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))


@router.get("/api/queue", response_model=S.QueueData)
def get_queue(q: str = "", group: str = "", offset: int = 0, limit: int = 100, sort: str = "", desc: bool = False):
    return _run(lambda: queue.snapshot(db.connect(), context.comfy_client, context.monitor, q=q, group=group, offset=offset,
                                       limit=min(max(limit, 1), 500), sort=sort, desc=desc))


@router.post("/api/queue/move", response_model=S.Moved)
def move(body: MoveIn):
    return _run(lambda: queue.move(db.connect(), body.ids, body.to, body.ref))


class PausedIn(BaseModel):
    paused: bool


@router.put("/api/queue/paused", response_model=S.Paused)
def paused(body: PausedIn):
    """Pause (after the running job) or resume the queue."""
    return _run(lambda: {"paused": queue.set_paused(db.connect(), context.comfy_client, body.paused)})


@router.post("/api/queue/stop", response_model=S.Stopped)
def stop():
    """Pause now: the running job stops and goes back to the top of the queue."""
    return _run(lambda: queue.stop(db.connect(), context.comfy_client))


@router.post("/api/queue/clear", response_model=S.Cleared)
def clear():
    """Every waiting job cancelled (the running one goes on)."""
    return {"cleared": jobqueue.clear(db.connect())}


@router.post("/api/queue/cancel", response_model=S.Cancelled)
def cancel(body: IdsIn):
    return _run(lambda: queue.cancel(db.connect(), context.comfy_client, body.ids))


@router.get("/api/queue/{pid}/workflow/{name}", response_model=S.Json)
def workflow(pid: str, name: str):
    """A job's workflow as a file (the name is only for ComfyUI: what it calls the dropped workflow)."""
    c = db.connect()
    wf = jobqueue.workflow_of(c, pid) or jobqueue.graph_of(c, pid)
    if not wf:
        raise HTTPException(404, "no such job")
    return wf


@router.post("/api/queue/name", response_model=S.Named)
def name_prompts(body: NameIn):
    r = _run(lambda: queue.name_prompts(db.connect(), body.ids, body.alias))
    if not r["prompts"]:
        raise HTTPException(400, "no prompt found in these jobs")
    return r
