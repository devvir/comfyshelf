"""Bringing in another ComfyUI's queue: the jobs waiting there (in ComfyUI's own queue, or held by the Queue
Manager extension, whichever has them) queued on the engine here, in their order, with their workflows. Nothing
there changes: clear it there once they're here.

A job the engine can't take (a node it lacks: its pack isn't installed yet) is counted with the reason, so the
packs can be installed and the import run again (jobs already brought in are skipped: by their prompt id)."""
from __future__ import annotations

import threading
from collections import Counter

from . import comfy

state = {"running": False, "done": 0, "total": 0, "added": 0, "skipped": 0, "failed": 0, "reasons": {}, "error": None}
_lock = threading.Lock()
_brought: set[str] = set()   # source prompt ids already queued here (this run of the app)


def _source(url: str) -> comfy.Client:
    return comfy.Client(url.rstrip("/"), timeout=30)


def check(url: str) -> dict:
    """What waits there: in ComfyUI's own queue and in the Queue Manager's (when it has the extension)."""
    c = _source(url)
    q = c.get("/queue") or {}
    manager = c.manager()
    held = len(c._manager_pending(())) if manager else 0
    return {"comfyui": len(q.get("queue_pending") or []), "manager": manager, "manager_pending": held,
            "running": bool(q.get("queue_running"))}


def _jobs(url: str, source: str) -> list:
    c = _source(url)
    if source == "manager":
        return c._manager_pending(())
    return sorted((c.get("/queue") or {}).get("queue_pending") or [], key=lambda it: it[0] if isinstance(it, list) and it else 0)


def _bring(url: str, source: str, engine: comfy.Client) -> None:
    reasons: Counter = Counter()
    try:
        jobs = [j for j in _jobs(url, source) if isinstance(j, (list, tuple)) and len(j) > 2 and isinstance(j[2], dict)]
        state["total"] = len(jobs)
        for j in jobs:
            pid, graph = str(j[1]), j[2]
            extra = dict(j[3]) if len(j) > 3 and isinstance(j[3], dict) else {}
            if pid in _brought:
                state["skipped"] += 1
            else:
                extra.pop("client_id", None)
                try:
                    r = engine._req("POST", "/prompt", {"prompt": graph, "client_id": engine.client_id, "extra_data": {"preview_method": "auto", **extra}})
                    if r and r.get("node_errors"):
                        raise comfy.ComfyError(comfy.describe_error(r))
                    _brought.add(pid)
                    state["added"] += 1
                except comfy.ComfyError as e:
                    state["failed"] += 1
                    reasons[str(e)[:160]] += 1
                    state["reasons"] = dict(reasons.most_common(8))
            state["done"] += 1
    except comfy.ComfyError as e:
        state["error"] = str(e)
    finally:
        state["running"] = False
        engine.forget()


def start(url: str, source: str, engine: comfy.Client) -> None:
    with _lock:
        if state["running"]:
            raise RuntimeError("an import is running")
        state.update(running=True, done=0, total=0, added=0, skipped=0, failed=0, reasons={}, error=None)
    threading.Thread(target=_bring, args=(url, source, engine), daemon=True, name="queue-import").start()
