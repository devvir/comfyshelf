"""A job's memory, step by step: for each node the engine ran, when it began, what this process held of the
machine's memory as it began, and the most it held while the node ran. ComfyShelf's queue learns from it where in a
job the memory is taken (a model read in, a decode's frames) and how long before, so the room is kept for that step
and not for the whole job (app/steps.py in ComfyShelf). GET /comfyshelf/state carries it (state.py).

A job killed for memory leaves nothing else to learn from: the step that ran when the most was held says which one
took it."""
from __future__ import annotations

import time

LOOKS = 0.25  # seconds between two looks at the memory while a job runs: a step can take memory and give it back between two of the engine's events
MOST = 400    # steps kept for one job: a workflow that loops is not followed without end

_steps: list[dict] = []  # the job's, in the order they ran: {"node", "at", "ram", "most"}
_began: list = [0.0]     # when the job began
_node: list = [None]     # the node running now, as the engine says (its "executing" event)


def held() -> dict:
    """The machine's memory this process holds, in bytes, by kind (/proc/self/status):
    - own: what only this process holds and the system cannot take back (anonymous and shared memory, and what of
      it was swapped out). A model copied into memory is this; it is what a second engine cannot also have.
    - file: pages of files read through the system's cache (a model file mapped, not copied). Every engine reading
      the same file shares them, and the system takes them back when memory is short: never a reason to wait.
    {} where the system does not say (not Linux)."""
    try:
        kb = {}
        with open("/proc/self/status") as f:
            for line in f:
                k, _, v = line.partition(":")
                if k in ("RssAnon", "RssFile", "RssShmem", "VmSwap"):
                    kb[k] = int(v.split()[0]) * 1024
        if "RssAnon" not in kb:
            return {}
        return {"own": kb["RssAnon"] + kb.get("RssShmem", 0) + kb.get("VmSwap", 0), "file": kb.get("RssFile", 0)}
    except Exception:  # noqa: BLE001 - not Linux
        return {}


def begin() -> None:
    """A job begins: its steps are counted from here."""
    _steps.clear()
    _began[0] = time.time()
    _node[0] = None


def note(own: int | None) -> None:
    """What this process holds now, counted for the step that runs."""
    if isinstance(own, int) and _node[0] is not None and _steps and own > _steps[-1]["most"]:
        _steps[-1]["most"] = own


def step(node, own: int | None) -> None:
    """The engine starts a node (None: the job's last one ended). What the node before it took is counted first."""
    note(own)
    _node[0] = node
    if node is not None and len(_steps) < MOST:
        ram = own if isinstance(own, int) else 0
        _steps.append({"node": str(node), "at": round(time.time() - _began[0], 1), "ram": ram, "most": ram})


def most() -> dict | None:
    """The job's node that ran when this process held the most, and that much. None: no step yet."""
    top = max(_steps, key=lambda s: s["most"], default=None)
    return {"node": top["node"], "ram": top["most"]} if top and top["most"] else None


def said() -> dict:
    """The job's steps so far, and the node running now."""
    return {"node": _node[0], "steps": [dict(s) for s in _steps]}


def _watch(read=held) -> None:
    while True:
        time.sleep(LOOKS)
        if _node[0] is not None:
            note(read().get("own"))


def follow(prompt_server, on_begin=None, read=None) -> None:
    """Every job's steps are followed, from the engine's own events. on_begin: also called as a job begins."""
    import threading
    read = read or held
    threading.Thread(target=_watch, args=(read,), daemon=True, name="comfyshelf-memory").start()
    send = prompt_server.send_sync

    def send_sync(event, data, sid=None):
        try:
            if event == "execution_start":
                if on_begin:
                    on_begin()
                begin()
            elif event == "executing" and isinstance(data, dict):
                step(data.get("node"), read().get("own"))
            elif event == "progress":
                note(read().get("own"))
        except Exception:  # noqa: BLE001 - following a job must never be what stops it
            pass
        send(event, data, sid)

    prompt_server.send_sync = send_sync
