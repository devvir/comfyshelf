"""What the live preview shows: the running (or last) task's settings, its progress, and the
preview image: from the websocket (every task's, with ComfyShelf's engine; against another ComfyUI, tasks queued
elsewhere fall back to ComfyUI-bleh's last preview, when it has one)."""
from __future__ import annotations

import re

import hashlib
import time

from . import comfy, comfymeta, db
from .monitor import Monitor

_tasks: dict[str, dict] = {}   # prompt_id -> {"graph", "summary", "since"}
_last: dict[int | None, str] = {}  # for each space looking: the running task, or the last one seen
_bleh = {"pid": None, "etag": None, "stale": None}


def _latent_size(graph: dict) -> str | None:
    for n in graph.values():
        i = n.get("inputs", {}) if isinstance(n, dict) else {}
        if "Latent" in str(n.get("class_type", "")) and isinstance(i.get("width"), int) and isinstance(i.get("height"), int):
            return f"{i['width']}×{i['height']}"
    return None


def parse(graph: dict) -> dict:
    """The settings worth showing over the preview, with file names: named() puts the current aliases on
    them, so a cached one still shows a name given later."""
    try:
        m = comfymeta.parse_graph(graph)
    except Exception:  # not a workflow we understand: show what we can
        return {"nodes": len(graph), "size": _latent_size(graph)}
    return {
        "model_file": m["model"], "lora_files": [{"short": l["short"], "strength": l.get("strength_model")} for l in m["loras"]],
        "seed": m["seed"], "steps": m["steps"], "cfg": m["cfg"], "sampler": m["sampler"], "scheduler": m["scheduler"],
        "denoise": m["denoise"], "guidance": m["guidance"], "shift": m["shift"], "family": m["family"], "size": _latent_size(graph),
        "prompt_hash": m["prompt_hash"], "positive": (m["positive"] or "")[:240],
    }


def names(c) -> tuple[dict, dict]:
    return db.aliases(c), db.prompt_aliases(c)


def named(s: dict, al: dict, pal: dict) -> dict:
    if "model_file" not in s:
        return s
    out = {k: v for k, v in s.items() if k not in ("model_file", "lora_files")}
    out["model"] = al.get(("model", s["model_file"])) or s["model_file"]
    out["loras"] = [{"name": al.get(("lora", l["short"])) or l["short"], "strength": l["strength"]} for l in s["lora_files"]]
    out["prompt_alias"] = pal.get(s["prompt_hash"] or "")
    return out


def summary(c, graph: dict) -> dict:
    return named(parse(graph), *names(c))


# what a node of a standard kind is doing, in a word or two, by its class (the first that matches): the preview's pill
# says it while the box is closed. Any other node: its title.
STAGES = [(re.compile(p), name) for p, name in (
    (r"^VAEDecode", "VAE decode"), (r"^VAEEncode", "VAE encode"), (r"Lora", "Loading LoRA"),
    (r"^(CheckpointLoader|UNETLoader|unCLIPCheckpointLoader|ImageOnlyCheckpointLoader|DiffusersLoader)", "Loading model"),
    (r"^(CLIPLoader|DualCLIPLoader|TripleCLIPLoader|QuadrupleCLIPLoader)", "Loading text encoder"), (r"^VAELoader", "Loading VAE"),
    (r"TextEncode", "Encoding prompt"), (r"Sampler|^SamplerCustom", "Sampling"), (r"Detailer", "Detailing"), (r"ControlNet", "ControlNet"),
    (r"Upscale", "Upscaling"), (r"^LoadImage", "Loading image"), (r"^(SaveImage|PreviewImage|Save)", "Saving"))]


def _stage(graph: dict, node: str | None) -> str | None:
    """What a running node is doing, in a word or two (STAGES), else its title."""
    n = graph.get(node or "") if node else None
    kind = n.get("class_type", "") if isinstance(n, dict) else ""
    return next((name for p, name in STAGES if p.search(kind)), None) or _node_title(graph, node)


def stage_of(c, job_id: str, node: str | None) -> str | None:
    """What a running job is doing now (STAGES), from its graph."""
    from . import jobqueue
    graph = jobqueue.graph_of(c, job_id) if node else None
    return _stage(graph, node) if graph else None


def _node_title(graph: dict, node: str | None) -> str | None:
    n = graph.get(node or "") if node else None
    return ((n.get("_meta") or {}).get("title") or n.get("class_type")) if isinstance(n, dict) else None


def running_now() -> str | None:
    """The job the engine is working on now (its live side says so: started, not only handed to it)."""
    from . import context
    t = context.monitor.snapshot()["task"] if getattr(context, "monitor", None) else None
    return t["prompt_id"] if t else None


def is_ours(c, pid: str | None) -> bool:
    return bool(pid) and c.execute("SELECT 1 FROM submissions WHERE prompt_id=?", (pid,)).fetchone() is not None


def last_seen(who: int | None) -> str | None:
    """The task this space last saw running (its last frame stays in the preview box while nothing runs)."""
    return _last.get(who)


def status(c, client: comfy.Client, monitor: Monitor, running_id: str | None, who: int | None = None) -> dict:
    """The task for the preview box: settings, whether it runs, elapsed time and, for ours, step progress.
    running_id: the running job the request is shown (its space's; root's: the first). who: the space looking."""
    now = time.time()
    if running_id and running_id not in _tasks:
        from . import jobqueue
        graph = jobqueue.graph_of(c, running_id)
        _tasks[running_id] = {"graph": graph or {}, "summary": parse(graph or {}), "since": now}
        for k in list(_tasks)[:-20]:  # keep a few
            _tasks.pop(k)
    if running_id:
        _last[who] = running_id
    last = _last.get(who)
    snap = monitor.snapshot(running_id) if running_id else monitor.snapshot()  # this job's engine's, when one runs it
    if not last or last not in _tasks:
        return {"task": None, "live": {"connected": snap["connected"], "progress": None}}
    t = _tasks[last]
    lt = snap["task"] if snap["task"] and snap["task"]["prompt_id"] == running_id else None
    if lt:
        lt["node_title"] = _node_title(t["graph"], lt["node"])
        lt["stage"] = _stage(t["graph"], lt["node"])
    task = {"prompt_id": last, "running": last == running_id, "ours": is_ours(c, last),
            "elapsed": lt["elapsed"] if lt else now - t["since"], **named(t["summary"], *names(c))}
    return {"task": task, "live": {"connected": snap["connected"], "progress": lt}}


def preview(client: comfy.Client, monitor: Monitor, running_id: str | None = None, ours_running: bool = False, last: str | None = None,
            bleh: bool = True):
    """(status, body, mime, etag, refresh_ms, job). Ours: the websocket's latest frame. Others: bleh's,
    but not the picture left over from the previous task. job: the job the frame is of.
    running_id: the running job asked about (None: none runs); last: the task last seen, whose final frame shows while idle.
    bleh False: no frame from bleh. bleh shows whatever any engine's sampler drew last, whoever's job it is, so only
    root is shown it."""
    f = monitor.latest_frame(running_id or last)  # idle: the last task's final frame, if it was ours
    if f:
        return 200, f["data"], f["mime"], f'"ws-{f["n"]}"', 1000, running_id or last
    if running_id and ours_running or not bleh:
        return 204, b"", None, None, 1000, None  # ours, before its first step: nothing to show yet
    code, body, headers = client.get_raw("/bleh/last_preview")
    if code == 404:
        return 204, b"", None, None, 2000, None  # no bleh: nothing to show until the websocket has a frame
    if code != 200:
        return code, b"", None, None, 15000, None
    etag = '"' + hashlib.sha1(body).hexdigest()[:16] + '"'
    if running_id and running_id != _bleh["pid"]:  # a new task: the frame seen before it is the previous task's
        _bleh["stale"], _bleh["pid"] = _bleh["etag"], running_id
    _bleh["etag"] = etag
    refresh = int(headers.get("x-bleh-animation-duration") or headers.get("X-Bleh-Animation-Duration") or 5000)
    if etag == _bleh["stale"]:
        return 204, b"", None, None, min(refresh, 1500), None
    return 200, body, headers.get("Content-Type") or headers.get("content-type") or "image/webp", etag, refresh, running_id
