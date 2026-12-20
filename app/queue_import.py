"""Bringing in another ComfyUI's queue: the jobs waiting there (in ComfyUI's own queue, or held by the Queue
Manager extension, whichever has them) put in ComfyShelf's queue, in their order, with their workflows. Nothing
there changes: clear it there once they're here.

A job needing a node the engine lacks (its pack isn't installed yet) isn't sent at all: the node types are counted,
so their packs can be installed and the import run again. A job the engine refuses otherwise is counted with the
reason. Run again, jobs already brought in are skipped, by their prompt id (kept in
the data folder, so a restart in between doesn't bring them twice)."""
from __future__ import annotations

import contextvars
import hashlib
import json
import threading
import time
from collections import Counter
from pathlib import Path

from . import comfy, events, jobqueue

QM = "/queue_manager"  # the Queue Manager extension (github.com/QuietNoise/comfyui_queue_manager) in the other ComfyUI

state = {"running": False, "done": 0, "total": 0, "added": 0, "skipped": 0, "failed": 0, "reasons": {}, "missing": {}, "lacking": 0, "error": None, "url": None, "source": None, "waiting": False}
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


def _has_manager(c: comfy.Client) -> bool:
    return c.get_raw(QM + "/version")[0] == 200


def _manager_pending(c: comfy.Client) -> list:
    """Every pending job of the Queue Manager there, page by page."""
    out, n = [], 0
    while True:
        r = c._req("GET", f"{QM}/queue?route=queue&page={n}&page_size=200") or {}
        out += r.get("pending") or []
        if n >= (r.get("info") or {}).get("last_page", 0) or not r.get("pending"):
            return out
        n += 1


def check(url: str) -> dict:
    """What waits there: in ComfyUI's own queue and in the Queue Manager's (when it has the extension). A new
    attempt: the last import's error is cleared."""
    if not state["running"]:
        state["error"] = None
    c = _source(url)
    q = c.get("/queue") or {}
    manager = _has_manager(c)
    held = len(_manager_pending(c)) if manager else 0
    return {"comfyui": len(q.get("queue_pending") or []), "manager": manager, "manager_pending": held,
            "running": bool(q.get("queue_running"))}


def _jobs(url: str, source: str) -> list:
    c = _source(url)
    if source == "manager":
        return _manager_pending(c)
    return sorted((c.get("/queue") or {}).get("queue_pending") or [], key=lambda it: it[0] if isinstance(it, list) and it else 0)


def _digest(graph: dict) -> str:
    return hashlib.sha1(json.dumps(graph, sort_keys=True).encode()).hexdigest()


def _waiting_here(c) -> set[str]:
    """The jobs waiting or running here, by content: one brought before (by an earlier version, or whose id was
    lost) isn't queued twice."""
    return {_digest(json.loads(r["graph"])) for r in [*jobqueue.waiting(c), *([jobqueue.running(c)] if jobqueue.running(c) else [])]}


def _node_types(engine: comfy.Client) -> dict:
    """The engine's node definitions; while the engine starts, waited for (up to a few minutes)."""
    for _ in range(90):
        try:
            return engine.object_info(cache_s=0)
        except comfy.ComfyError as e:
            if not e.starting:
                raise
            state["waiting"] = True
            _changed()
            time.sleep(2)
    raise comfy.ComfyError("The engine did not start in time.")


_changed = events.throttled("queue_import.changed")  # the page that shows it reads it again: twice a second at most


def _bring(url: str, source: str, engine: comfy.Client) -> None:
    from . import db
    missing: Counter = Counter()  # node types the engine lacks: how many jobs need each
    try:
        c = db.connect()
        here = _waiting_here(c)
        known = set(_node_types(engine))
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
                jobqueue.add(c, graph, extra=extra, source="import")
                brought().add(pid)
                state["added"] += 1
                if state["added"] % 50 == 0:
                    _keep()
            state["done"] += 1
            _changed()
    except comfy.ComfyError as e:
        state["error"] = str(e)
    finally:
        _keep()
        state.update(running=False, waiting=False)
        _changed()


def start(url: str, source: str, engine: comfy.Client) -> None:
    with _lock:
        if state["running"]:
            raise RuntimeError("A queue import is already running.")
        state.update(running=True, done=0, total=0, added=0, skipped=0, failed=0, reasons={}, missing={}, lacking=0, error=None, url=url, source=source, waiting=False)
    here = contextvars.copy_context()  # the jobs land in the space of whoever started this
    _changed()
    threading.Thread(target=here.run, args=(_bring, url, source, engine), daemon=True, name="queue-import").start()
