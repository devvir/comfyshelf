"""Bringing in another ComfyUI's queue: the jobs waiting there (in ComfyUI's own queue, or held by the Queue
Manager extension, whichever has them) queued on the engine here, in their order, with their workflows. Nothing
there changes: clear it there once they're here.

A job needing a node the engine lacks (its pack isn't installed yet) isn't sent at all: the node types are counted,
so their packs can be installed and the import run again. A job the engine refuses otherwise is counted with the
reason. Run again, jobs already brought in are skipped, by their prompt id (kept in
the data folder, so a restart in between doesn't bring them twice)."""
from __future__ import annotations

import hashlib
import json
import threading
from collections import Counter
from pathlib import Path

from . import comfy

state = {"running": False, "done": 0, "total": 0, "added": 0, "skipped": 0, "failed": 0, "reasons": {}, "missing": {}, "lacking": 0, "error": None, "url": None, "source": None}
_lock = threading.Lock()
_brought: set[str] | None = None   # source prompt ids already queued here (read from the data folder once)


def _file() -> Path:
    from . import context
    return context.settings.data_dir / "queue-import.json"


def brought() -> set[str]:
    global _brought
    if _brought is None:
        try:
            _brought = set(json.loads(_file().read_text()))
        except (OSError, ValueError):
            _brought = set()
    return _brought


def _keep() -> None:
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(sorted(brought())))
    tmp.replace(f)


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


def _digest(graph: dict) -> str:
    return hashlib.sha1(json.dumps(graph, sort_keys=True).encode()).hexdigest()


def _waiting_here(engine: comfy.Client) -> set[str]:
    """The jobs the engine here has waiting or running, by content: one brought before (by an earlier version, or
    whose id was lost) isn't queued twice."""
    running, pending = engine.queue_items()
    return {_digest(it[2]) for it in [*running, *pending] if isinstance(it, (list, tuple)) and len(it) > 2 and isinstance(it[2], dict)}


def _bring(url: str, source: str, engine: comfy.Client) -> None:
    reasons: Counter = Counter()
    missing: Counter = Counter()  # node types the engine lacks: how many jobs need each
    try:
        here = _waiting_here(engine)
        known = set(engine.object_info(cache_s=0))
        jobs = [j for j in _jobs(url, source) if isinstance(j, (list, tuple)) and len(j) > 2 and isinstance(j[2], dict)]
        state["total"] = len(jobs)
        for j in jobs:
            pid, graph = str(j[1]), j[2]
            extra = dict(j[3]) if len(j) > 3 and isinstance(j[3], dict) else {}
            lacks = {n.get("class_type") for n in graph.values() if isinstance(n, dict)} - known - {None}
            if pid in brought() or _digest(graph) in here:
                state["skipped"] += 1
            elif lacks:  # not sent: ComfyUI would only refuse it (and log a warning for each)
                state["lacking"] += 1
                missing.update(lacks)
                state["missing"] = dict(missing)
            else:
                extra.pop("client_id", None)
                try:
                    r = engine._req("POST", "/prompt", {"prompt": graph, "client_id": engine.client_id, "extra_data": {"preview_method": "auto", **extra}})
                    if r and r.get("node_errors"):
                        raise comfy.ComfyError(comfy.describe_error(r))
                    brought().add(pid)
                    state["added"] += 1
                    if state["added"] % 50 == 0:
                        _keep()
                except comfy.ComfyError as e:
                    state["failed"] += 1
                    reasons[str(e)[:160]] += 1
                    state["reasons"] = dict(reasons.most_common(8))
            state["done"] += 1
    except comfy.ComfyError as e:
        state["error"] = str(e)
    finally:
        _keep()
        state["running"] = False
        engine.forget()


def start(url: str, source: str, engine: comfy.Client) -> None:
    with _lock:
        if state["running"]:
            raise RuntimeError("an import is running")
        state.update(running=True, done=0, total=0, added=0, skipped=0, failed=0, reasons={}, missing={}, lacking=0, error=None, url=url, source=source)
    threading.Thread(target=_bring, args=(url, source, engine), daemon=True, name="queue-import").start()
