"""The machine's engines, one for each card (app/engines.py): what each is doing, for root. Which card a waiting job
runs on (Run on) is the Queue's (routes/queue.py)."""
from __future__ import annotations

import time

from fastapi import APIRouter

from .. import db, engines, jobqueue, may
from .. import schemas as S

router = APIRouter(dependencies=[may.root])


@router.get("/api/engines", response_model=list[S.CardEngine])
def get_engines():
    """Each engine: running a job, idle, set aside after failures of its own, or not answering. Its memory as last
    known: the engines are asked again beside the request, for the next one (the page asks every few seconds)."""
    all_ = engines.machine
    if all_ is None:
        return []
    c = db.connect()
    runs, off = jobqueue.running_jobs(c), engines.stopped(c)
    if len(all_) > 1:
        for i, e in enumerate(all_):
            engines.look_later(e, i)
    out = []
    for i, e in enumerate(all_):
        job = next((r["id"] for r in runs if all_.of(r) is e), None)
        state = "stopped" if e.id in off else "stuck" if e.stuck_since else "aside" if e.aside else "silent" if e.silent_since else "running" if job else "waiting" if e.waits else "idle"
        out.append({"id": e.id, "label": engines.name(e, i, ask=False) if len(all_) > 1 else e.label or e.id, "state": state, "job": job, "why": e.why if e.aside or e.stuck_since else None,
                    "again": e.aside_until if e.aside else None, "again_in": round(e.aside_until - time.time()) if e.aside else None, "models": sorted(e.models or ()), "free": e.free, "total": e.total})
    return out


@router.get("/api/engines/speed", response_model=S.Speed)
def get_speed():
    """Every card on one job (speed.py): whether root turned it on, and whether a job can be given every card now
    (when not, why)."""
    from .. import speed
    if engines.machine is None or len(engines.machine) < 2:
        return {"on": False, "ready": False, "why": None}
    ready, why = speed.state(engines.machine) if speed.on() else (False, None)
    return {"on": speed.on(), "ready": ready, "why": why}
