"""The Queue tab: ComfyShelf's queue (jobqueue.py): moving, pausing, stopping and cancelling jobs, the finished ones."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import comfy, context, db, jobqueue, may, placeholders, queue, users

from .. import schemas as S
from ..states import JOB

router = APIRouter(dependencies=[may.anyone])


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


def _own(ids: list[str], change: bool = False) -> list[str]:
    """These job ids, as far as they are in the request's space (root: all of them; to change them, not those of
    another user's own space)."""
    return users.own_jobs(db.connect(), ids, change)


def _root_only() -> None:
    w = users.current()
    if w and not w.root:
        raise HTTPException(403, "Only root can pause, stop or clear the queue.")


@router.get("/api/queue", response_model=S.QueueData)
def get_queue(q: str = "", group: str = "", offset: int = 0, limit: int = 100, sort: str = "", desc: bool = False):
    return _run(lambda: queue.snapshot(db.connect(), context.comfy_client, context.monitor, q=q, group=group, offset=offset,
                                       limit=min(max(limit, 1), 500), sort=sort, desc=desc))


@router.post("/api/queue/move", response_model=S.Moved, dependencies=[may.root])
def move(body: MoveIn):
    return _run(lambda: queue.move(db.connect(), _own(body.ids), body.to, body.ref))


class PausedIn(BaseModel):
    paused: bool


@router.put("/api/queue/paused", response_model=S.Paused, dependencies=[may.root])
def paused(body: PausedIn):
    """Pause (after the running job) or resume the queue."""
    _root_only()
    return _run(lambda: {"paused": queue.set_paused(db.connect(), context.comfy_client, body.paused)})


@router.post("/api/queue/stop", response_model=S.Stopped, dependencies=[may.root])
def stop():
    """Pause now: the running job stops and goes back to the top of the queue."""
    return _run(lambda: queue.stop(db.connect(), context.comfy_client))


@router.post("/api/queue/clear", response_model=S.Cleared, dependencies=[may.member])
def clear():
    """Every waiting job cancelled (the running one goes on). root: the whole queue. A user: their space's jobs."""
    c, w = db.connect(), users.current()
    if w is None or w.root:
        return {"cleared": jobqueue.clear(c)}
    mine = [r[0] for r in c.execute(f"SELECT id FROM queue WHERE state = '{JOB.WAITING}' AND profile = ?", (w.profile["id"],))]
    return {"cleared": queue.cancel(c, context.comfy_client, mine)["cancelled"] if mine else 0}


@router.post("/api/queue/cancel", response_model=S.Cancelled)
def cancel(body: IdsIn):
    return _run(lambda: queue.cancel(db.connect(), context.comfy_client, _own(body.ids)))


@router.get("/api/queue/{pid}/workflow/{name}", response_model=S.Json)
def workflow(pid: str, name: str):
    """A job's workflow as a file (the name is only for ComfyUI: what it calls the dropped workflow)."""
    c = db.connect()
    wf = (jobqueue.workflow_of(c, pid) or jobqueue.graph_of(c, pid)) if _own([pid]) else None
    if not wf:
        raise HTTPException(404, "That job no longer exists.")
    return wf


@router.get("/api/queue/{pid}/graph", response_model=S.Json)
def job_graph(pid: str):
    """A job's full graph, as the engine is (or was) handed it: what the side panel and the Queue tab show."""
    c = db.connect()
    g = jobqueue.graph_of(c, pid) if _own([pid]) else None
    if not g:
        raise HTTPException(404, "That job no longer exists.")
    return g


class RateJobsIn(BaseModel):
    ids: list[str]
    stars: int = Field(ge=0, le=5)  # 0: none


@router.post("/api/queue/rate", response_model=S.Ok)
def rate_jobs(body: RateJobsIn):
    """Your stars for the images jobs will make, given as each arrives (an image being made can be rated already)."""
    from ..attributes import storage
    c, ids = db.connect(), _own(body.ids, change=True)
    for pid in ids:
        row = c.execute("SELECT * FROM queue WHERE id = ?", (pid,)).fetchone()
        iid = jobqueue.image_of(c, row) if row else None
        if iid is not None:  # its image is here already: its stars
            sha = c.execute("SELECT sha256 FROM images WHERE id = ?", (iid,)).fetchone()[0]
            if body.stars:
                storage.put(c, "stars", row["profile"], "image", [sha], [body.stars])
            else:
                storage.drop_own(c, "stars", row["profile"], [sha])
        elif row and c.execute("SELECT 1 FROM images WHERE sha256 = ?", (placeholders.sha_of(pid),)).fetchone():  # its image in the gallery, not generated yet
            if body.stars:
                storage.put(c, "stars", row["profile"], "image", [placeholders.sha_of(pid)], [body.stars])
            else:
                storage.drop_own(c, "stars", row["profile"], [placeholders.sha_of(pid)])
        jobqueue.give(c, [pid], "stars", body.stars or None, done=True)
    c.commit()
    return {"ok": True}


@router.post("/api/queue/name", response_model=S.Named)
def name_prompts(body: NameIn):
    r = _run(lambda: queue.name_prompts(db.connect(), _own(body.ids, change=True), body.alias))
    if not r["prompts"]:
        raise HTTPException(400, "These jobs have no prompt to name.")
    return r
