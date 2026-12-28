"""What this engine holds, for ComfyShelf's queue to choose by (notes/multi-gpu.md): GET /comfyshelf/state says which
models are loaded and how much of the card's memory they take, how much of the card is free (whoever uses the rest),
the most memory the last job took, and that job's steps (steps.py). ComfyUI's own /system_stats does not say what is loaded, and on some cards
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


def read() -> dict:
    import torch

    import comfy.model_management as mm

    from . import steps
    device = mm.get_torch_device()
    m = steps.held()
    steps.note(m.get("own"))
    # ram: what counts against the machine's memory for this engine (own). Not the files it reads through the cache:
    # counted, two engines on the same mapped model looked twice as large as the machine.
    return {"card": _card(torch, device), "loaded": _loaded(mm), "ram": m.get("own"), "ram_file": m.get("file"),
            "ram_most": steps.most(), **steps.said()}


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

    from . import steps
    steps.follow(prompt_server, on_begin=new_job)  # the peak is counted per job, and its steps followed
