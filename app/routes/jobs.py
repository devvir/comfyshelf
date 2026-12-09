"""Scan and move, run in the background; how every background worker is doing."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import jobs, may, users, workers
from ..context import rel, settings

from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.post("/api/jobs/{name}", response_model=S.JobStarted, dependencies=[may.member])
def run_job(name: str, dry_run: bool = False):
    if name not in ("scan", "move", "scan+move", "watch"):
        raise HTTPException(404)
    if not jobs.start(name, settings, dry_run=dry_run):
        raise HTTPException(409, "A scan or a move is already running.")
    return {"started": name, "dry_run": dry_run}


@router.get("/api/jobs", response_model=S.JobState)
def job_state():
    s = dict(jobs.state)
    if isinstance(s.get("result"), dict) and "plan" in s["result"]:
        s["result"] = {k: v for k, v in s["result"].items() if k != "plan"} | {"plan_preview": [
            {"src": rel(m["src"]), "dst": rel(m["dst"])} for m in s["result"]["plan"][:300]]}
    if not users.is_root():  # the log and the plan name files of every space: root's
        return s | {"log": [], "result": {k: v for k, v in s["result"].items() if k != "plan_preview"} if isinstance(s.get("result"), dict) else s.get("result")}
    return s | {"log": list(jobs.log_lines)[-120:]}


@router.get("/api/workers", response_model=list[S.WorkerState])
def worker_state():
    return workers.status()
