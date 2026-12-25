"""What this engine holds, for ComfyShelf's queue to choose by (notes/multi-gpu.md): GET /comfyshelf/state says which
models are loaded and how much of the card's memory they take, how much of the card is free (whoever uses the rest),
and the most memory the last job took. ComfyUI's own /system_stats does not say what is loaded, and on some cards
counts only its own use.

Everything here reads ComfyUI's and PyTorch's own figures. A figure a release or a card does not give is left out
(null), never guessed."""
from __future__ import annotations


def _card(torch, device) -> dict:
    """The card's memory in bytes: total and free as its runtime reports them for the whole card (other programs'
    use included, where the runtime knows it), and the most this process took since the last job began."""
    kind = getattr(device, "type", "cpu")
    backend = getattr(torch, kind, None) if kind not in ("cpu", "mps") else None
    out: dict = {"kind": kind, "total": None, "free": None, "peak": None, "own": None, "card_wide": False}
    if backend is None:
        return out
    try:
        free, total = backend.mem_get_info(device)  # the whole card's, as the driver says
        out.update(free=int(free), total=int(total), card_wide=True)
    except Exception:  # noqa: BLE001 - this runtime has no card-wide figure: ComfyUI's own (its use only)
        try:
            import comfy.model_management as mm
            out.update(free=int(mm.get_free_memory(device)), total=int(mm.get_total_memory(device)))
        except Exception:  # noqa: BLE001
            pass
    try:
        out["peak"] = int(backend.max_memory_allocated(device))
    except Exception:  # noqa: BLE001
        pass
    try:
        out["own"] = int(backend.memory_reserved(device))  # what this process holds of the card, in use or kept for later
    except Exception:  # noqa: BLE001
        pass
    return out


def _loaded(mm) -> list[dict]:
    """Each model ComfyUI holds: what it is, its size, and how much of it is on the card."""
    out = []
    for m in list(getattr(mm, "current_loaded_models", [])):
        one: dict = {"name": None, "size": None, "on_card": None}
        try:
            one["name"] = type(m.model.model).__name__
        except Exception:  # noqa: BLE001
            pass
        for key, ask in (("size", "model_memory"), ("on_card", "model_loaded_memory")):
            try:
                one[key] = int(getattr(m, ask)())
            except Exception:  # noqa: BLE001
                pass
        out.append(one)
    return out


def _memory() -> dict:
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


# the job's node that ran when this process held the most of the machine's memory, and that much: what says which
# step of a job that ran out of memory took it (a model moved off the card, a decode's frames, a text encoder)
_most: dict = {"node": None, "ram": 0}
_node: list = [None]  # the node running now, as the engine says (its "executing" event)


def _note(own: int | None) -> None:
    if isinstance(own, int) and _node[0] is not None and own > _most["ram"]:
        _most.update(node=_node[0], ram=own)


def _watch() -> None:
    """While a job runs, what this process holds is looked at four times a second: a step can take memory and give it
    back between two of the engine's events, and a job killed for memory leaves nothing else to learn from."""
    import time
    while True:
        time.sleep(0.25)
        if _node[0] is not None:
            _note(_memory().get("own"))


def read() -> dict:
    import torch

    import comfy.model_management as mm
    device = mm.get_torch_device()
    m = _memory()
    _note(m.get("own"))
    # ram: what counts against the machine's memory for this engine (own). Not the files it reads through the cache:
    # counted, two engines on the same mapped model looked twice as large as the machine.
    return {"card": _card(torch, device), "loaded": _loaded(mm), "ram": m.get("own"), "ram_file": m.get("file"),
            "ram_most": dict(_most) if _most["node"] is not None else None}


def new_job() -> None:
    """A job begins: the peak is counted from here."""
    try:
        import torch

        import comfy.model_management as mm
        device = mm.get_torch_device()
        backend = getattr(torch, getattr(device, "type", "cpu"), None)
        backend.reset_peak_memory_stats(device)
    except Exception:  # noqa: BLE001 - no such counter here
        pass


def serve(prompt_server) -> None:
    """The route, and the peak counted per job (reset when the engine starts a job)."""
    from aiohttp import web

    @prompt_server.routes.get("/comfyshelf/state")
    async def state(request):  # noqa: ARG001
        try:
            # read beside the server's loop: the card's driver can take its time to say its memory while the card is
            # at work, and every other request to this engine would wait behind it
            import asyncio
            return web.json_response(await asyncio.get_running_loop().run_in_executor(None, read))
        except Exception as e:  # noqa: BLE001
            return web.json_response({"error": str(e)}, status=500)

    import threading
    threading.Thread(target=_watch, daemon=True, name="comfyshelf-memory").start()
    send = prompt_server.send_sync

    def send_sync(event, data, sid=None):
        if event == "execution_start":
            new_job()
            _most.update(node=None, ram=0)
            _node[0] = None
        elif event in ("executing", "progress") and isinstance(data, dict):
            _note(_memory().get("own"))  # what the node that ran until now took, before the next one starts
            if event == "executing":
                _node[0] = data.get("node")
        send(event, data, sid)

    prompt_server.send_sync = send_sync
