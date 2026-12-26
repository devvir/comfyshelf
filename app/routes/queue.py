"""The Queue tab: ComfyShelf's queue (jobqueue.py): moving, pausing, stopping and cancelling jobs, the finished ones."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from .. import comfy, context, db, events, jobqueue, may, orders, queue, users

from .. import schemas as S
from ..states import JOB

router = APIRouter(dependencies=[may.anyone])


class MoveIn(BaseModel):
    ids: list[str]
    to: str                 # top | bottom | up | down | before | after
    ref: str | None = None  # the job to go before/after


class IdsIn(BaseModel):
    ids: list[str]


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


@router.get("/api/queue", response_model=S.QueueData)
def get_queue(q: str = "", group: str = "", offset: int = 0, limit: int = 100, sort: str = "", desc: bool = False, light: bool = False):
    """light: the running jobs and the page alone (what the tab shows first); the queue's sums and the finished jobs
    are asked for beside it (/api/queue/totals, /api/queue/finished)."""
    return _run(lambda: queue.snapshot(db.connect(), context.monitor, q=q, group=group, offset=offset,
                                       limit=min(max(limit, 1), 500), sort=sort, desc=desc, light=light))


@router.get("/api/queue/totals", response_model=S.QueueTotals)
def queue_totals():
    """When the queue will be done, how many jobs can't be estimated, and the duplicates."""
    return _run(lambda: queue.totals(db.connect(), context.monitor))


@router.get("/api/queue/finished", response_model=S.QueueFinished)
def queue_finished():
    return {"finished": _run(lambda: queue.finished_jobs(db.connect()))}


@router.get("/api/queue/ids", response_model=S.QueueIds)
def queue_ids(q: str = "", group: str = "", sort: str = "", desc: bool = False, key: str = ""):
    """The ids of every job listed (every page), in the order listed; key: one group's. For selecting them all: the
    list itself sends one page."""
    ids = _run(lambda: queue.snapshot(db.connect(), q=q, group=group, sort=sort, desc=desc, ids_of=key))
    if isinstance(ids, queue.RawIds):  # the whole queue's: the database's own JSON, not checked id by id on the way out
        return Response(content='{"ids":' + ids + "}", media_type="application/json")
    return {"ids": ids}


@router.post("/api/queue/cancel_duplicates", response_model=S.Cancelled)
def cancel_duplicates():
    """Every waiting job that makes an image again (the same as a job ahead, or one already in the gallery): cancelled."""
    c, w = db.connect(), users.current()
    only = None if w is None or w.root else users.profile_id()
    ids = queue._dups(c, only, users.profile_id(), ids=True)
    return _run(lambda: jobqueue.cancel(c, context.comfy_client, _own(ids), wait=False))


@router.post("/api/queue/move", response_model=S.Moved, dependencies=[may.root])
def move(body: MoveIn):
    return _run(lambda: jobqueue.move(db.connect(), _own(body.ids), body.to, body.ref))


class PinIn(BaseModel):
    ids: list[str]
    engine: str | None = None  # gpu0, gpu1...; None: any card again


@router.put("/api/queue/pin", response_model=S.Pinned, dependencies=[may.root])
def pin(body: PinIn):
    """Run on: which card these waiting jobs run on (root's choice, when root knows better than the picking)."""
    from .. import engines
    if body.engine is not None and not any(e.id == body.engine for e in (engines.machine or [])):
        raise HTTPException(404, "That card is not one of this machine's.")
    return _run(lambda: jobqueue.pin(db.connect(), _own(body.ids), body.engine))


@router.post("/api/queue/anyway", response_model=S.Pinned)
def send_anyway(body: IdsIn):
    """These jobs, waiting for a card free of other programs, run without waiting for that."""
    return {"pinned": jobqueue.send_anyway(db.connect(), _own(body.ids))}


class PausedIn(BaseModel):
    paused: bool


@router.put("/api/queue/paused", response_model=S.Paused, dependencies=[may.root])
def paused(body: PausedIn):
    """Pause (after the running job) or resume the queue. Resumed, the queue's worker is woken: the request itself
    asks no engine anything."""
    on = jobqueue.set_paused(db.connect(), body.paused)
    if not on:
        jobqueue.wake()
    return {"paused": on}


@router.post("/api/queue/stop", response_model=S.Stopped, dependencies=[may.root])
def stop():
    """Pause now: the running jobs stop and go back to the top of the queue. The queue is paused when this answers;
    the engines are told beside it, and the jobs are back in line once they have let go."""
    return _run(lambda: jobqueue.stop_soon(db.connect(), context.comfy_client))


@router.post("/api/queue/clear", response_model=S.Cleared, dependencies=[may.member])
def clear():
    """Every waiting job cancelled (the running one goes on). root: the whole queue. A user: their space's jobs."""
    c, w = db.connect(), users.current()
    orders.drop(c, None if w is None or w.root else w.profile["id"])  # nor are the jobs still being added
    if w is None or w.root:
        return {"cleared": jobqueue.clear(c)}
    mine = [r[0] for r in c.execute(f"SELECT id FROM queue WHERE state = '{JOB.WAITING}' AND profile = ?", (w.profile["id"],))]
    return {"cleared": jobqueue.cancel(c, context.comfy_client, mine, wait=False)["cancelled"] if mine else 0}


@router.post("/api/queue/adding/stop", response_model=S.AddingStopped, dependencies=[may.adds])
def stop_adding():
    """Files asked for whose jobs are still being added: no more of them. The jobs already added stay. root: every
    space's. A user: their space's."""
    w = users.current()
    return {"stopped": orders.drop(db.connect(), None if w is None or w.root else w.profile["id"])}


@router.post("/api/queue/finished/clear", response_model=S.Ok, dependencies=[may.member])
def clear_finished():
    """The Finished list emptied: root's, for every space; a user's, for their space. The jobs themselves stay."""
    w = users.current()
    space = None if w is None or w.root else w.profile["id"]
    queue.clear_finished(db.connect(), space)
    events.emit("queue.changed", space)
    return {"ok": True}


@router.post("/api/queue/cancel", response_model=S.Cancelled)
def cancel(body: IdsIn):
    return _run(lambda: jobqueue.cancel(db.connect(), context.comfy_client, _own(body.ids), wait=False))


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


class JobsIn(BaseModel):
    ids: list[str]


@router.post("/api/queue/images", response_model=S.JobImages)
def job_images(body: JobsIn):
    """These jobs' images, as the gallery's cards (a waiting job's is read from the job: waiting.py), so what is done
    to an image (its attributes, its stars) is done to a job's the same way."""
    from .. import waiting
    from ..query import card_cols, cards
    c, ids = db.connect(), _own(body.ids)
    rows = [c.execute("SELECT * FROM queue WHERE id = ?", (pid,)).fetchone() for pid in ids]
    iids = [i for i in (jobqueue.image_of(c, r) for r in rows if r) if i is not None]
    if not iids:
        return {"items": []}
    card = cards(c)
    marks = ",".join("?" * len(iids))
    got = c.execute(f"SELECT {card_cols()} FROM images WHERE id IN ({marks})", iids).fetchall()
    if any(i < 0 for i in iids):
        got += c.execute(f"SELECT {card_cols()} FROM {waiting.source(c)} WHERE id IN ({marks})", iids).fetchall()
    return {"items": [card(r) for r in got]}
