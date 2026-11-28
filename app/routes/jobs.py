"""Scan and move, run in the background."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import jobs
from ..context import rel, settings

router = APIRouter()


@router.post("/api/jobs/{name}")
def run_job(name: str, dry_run: bool = False):
    if name not in ("scan", "move", "scan+move"):
        raise HTTPException(404)
    if not jobs.start(name, settings, dry_run=dry_run):
        raise HTTPException(409, "another job is running")
    return {"started": name, "dry_run": dry_run}


@router.get("/api/jobs")
def job_state():
    s = dict(jobs.state)
    if isinstance(s.get("result"), dict) and "plan" in s["result"]:
        s["result"] = {k: v for k, v in s["result"].items() if k != "plan"} | {"plan_preview": [
            {"src": rel(m["src"]), "dst": rel(m["dst"])} for m in s["result"]["plan"][:300]]}
    return s | {"log": list(jobs.log_lines)[-120:], "settings": {
        "scan_dirs": [str(p) for p in settings.scan_dirs], "sorted_dir": str(settings.sorted_dir),
        "auto_scan_minutes": settings.auto_scan_minutes, "auto_move": settings.auto_move, "min_age_seconds": settings.min_age_seconds}}
