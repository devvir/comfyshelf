"""Failed jobs, kept until seen to (app/failed.py): a space's own, listed by how they failed, queued again, dismissed. A failed
job is still a job: New task and the canvas open it by its id, as they do one in line."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from .. import db, failed, may, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


def _only() -> int:
    """Whose failed jobs: those of the space the user is in, root's own included. A failed job shows its prompt and
    its error: another space's are not root's to read because root can."""
    return users.profile_id()


@router.get("/api/queue/failed", response_model=S.FailedJobs)
def listing(error: str | None = None, offset: int = 0, limit: int = 50):
    """The ways jobs failed (groups), and a page of the jobs of one of them (error: its key) or of all."""
    c = db.connect()
    return {"total": failed.count(c, _only()), "groups": failed.groups(c, _only()),
            "jobs": failed.jobs(c, _only(), error, max(0, offset), min(max(limit, 1), 200))}


@router.get("/api/queue/failed/count", response_model=S.FailedDone)
def count():
    """How many failed jobs are kept: what the Queue's button says."""
    return {"n": failed.count(db.connect(), _only())}


class Which(BaseModel):
    ids: list[str] | None = None   # these jobs
    error: str | None = None       # or every job that failed this way (a group's key)
    all: bool = False              # or every failed job
    front: bool = False            # queued again at the top of the line
    tasks: bool = False            # only the jobs New task can open (those that make an image or a video)


def _ids(body: Which, change: bool = True) -> list[str]:
    """The jobs meant, as far as the request may touch them (change: to queue them; root only looks and removes in
    another user's own space)."""
    c = db.connect()
    ids = body.ids if body.ids is not None else failed.ids(c, _only(), None if body.all else body.error or "", tasks=body.tasks)
    return users.own_jobs(c, ids, change)


@router.post("/api/queue/failed/again", response_model=S.FailedDone, dependencies=[may.adds])
def again(body: Which):
    """These failed jobs wait again, as they were."""
    return {"n": failed.again(db.connect(), _ids(body), body.front)}


@router.post("/api/queue/failed/dismiss", response_model=S.FailedDone, dependencies=[may.member])
def dismiss(body: Which):
    """These failed jobs are no longer kept."""
    return {"n": failed.dismiss(db.connect(), _ids(body, change=False))}


@router.post("/api/queue/failed/ids", response_model=S.QueueIds)
def ids(body: Which):
    """The ids of a group's jobs (or of all): what New task opens for several."""
    return {"ids": _ids(body)}
