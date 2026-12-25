"""What is newer than what runs, for the Update window: ComfyShelf itself (the launcher's git, through the builder),
ComfyUI's release, and each node pack of the engine. They are looked for side by side, and one that cannot be reached
says so without hiding the rest. What was found is kept for a few minutes: opening the window again asks nobody."""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import manager

KEEP = 600.0  # seconds a look stays good
AT_ONCE = 8   # looks side by side: a pack is one request each
_found: dict = {}
_lock = threading.Lock()  # one look at a time: a second page waits for the first one's answer


def forget() -> None:
    """Something was updated: the next look asks again."""
    _found.clear()


def _shelf() -> dict:
    try:
        return manager.shelf_updates()
    except manager.ManagerError as e:
        return {"error": str(e)}


def _comfyui() -> dict:
    now = manager.read_version()
    try:
        latest = next(iter(manager.releases()), None)
    except manager.ManagerError as e:
        return {"now": now, "error": str(e)}
    return {"now": now, "latest": latest, "newer": bool(latest) and latest != now}


def _pack(p: manager.Pack) -> dict:
    out = {"url": p.url, "dir": p.dir, "now": p.commit}
    try:
        head = manager.head_commit(p.url)
    except manager.ManagerError as e:
        return {**out, "error": str(e)}
    return {**out, "latest": None if p.commit and head.startswith(p.commit) else head}


def look(again: bool = False) -> dict:
    with _lock:
        if not again and _found and time.time() - _found["checked"] < KEEP:
            return dict(_found)
        with ThreadPoolExecutor(AT_ONCE) as pool:
            shelf, comfyui = pool.submit(_shelf), pool.submit(_comfyui)
            packs = list(pool.map(_pack, manager.read_packs()[1]))
            got = {"shelf": shelf.result(), "comfyui": comfyui.result(), "packs": packs, "checked": time.time()}
        _found.clear()
        _found.update(got)
        return got
