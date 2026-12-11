"""Which checkers this engine can run: its hardware (as the engine reports it), each checker's needs, and the
best of them picked by default."""
from __future__ import annotations

from .. import comfy
from . import ALL, GB, Checker, Model


def hardware(client) -> dict:
    """The engine's hardware: {kind: cuda, xpu, cpu..., name, gb (its GPU's memory)}; kind None when the engine
    does not answer."""
    try:
        stats = client.get("/system_stats", cache_s=30) or {}
    except comfy.ComfyError:  # down or starting: nothing known
        return {"kind": None, "name": "", "gb": 0}
    devices = stats.get("devices") or []
    gpu = next((d for d in devices if str(d.get("type") or "").lower() not in ("cpu", "")), None)
    if gpu:
        return {"kind": str(gpu.get("type")).lower(), "name": str(gpu.get("name") or ""), "gb": round((gpu.get("vram_total") or 0) / GB, 1)}
    return {"kind": "cpu", "name": "processor", "gb": 0}


def need(c: Checker, m: Model | None) -> float:
    return (m.gpu_gb if m and m.gpu_gb else 0) or c.needs.gpu_gb


def fit(c: Checker, m: Model | None, hw: dict, slow_ok: bool) -> dict:
    """{ok, device (gpu, cpu), slow, why}: whether this checker, with this model, runs on this engine, where, and a
    sentence when it does not, or runs slowly."""
    no = lambda why: {"ok": False, "device": None, "slow": False, "why": why}  # noqa: E731
    if c.unavailable:
        return no(c.unavailable)
    if c.fits:
        return c.fits(hw, slow_ok)
    if hw["kind"] is None:
        return no("The engine did not say what hardware it has.")
    gb = need(c, m)
    on_gpu = hw["kind"] != "cpu"
    if on_gpu and (not gb or gb <= hw["gb"]):
        return {"ok": True, "device": "gpu", "slow": False, "why": ""}
    if c.needs.cpu == "fine":
        return {"ok": True, "device": "cpu", "slow": False, "why": ""}
    if on_gpu:
        why = f"Needs a GPU with {gb:g} GB. This one has {hw['gb']:g} GB."
    else:
        why = "Needs a GPU. On the processor it takes minutes per image."
    if c.needs.cpu == "slow" and slow_ok:
        return {"ok": True, "device": "cpu", "slow": True, "why": why + " It runs on the processor, slowly."}
    return no(why)


def models(c: Checker, hw: dict, slow_ok: bool) -> list[dict]:
    """Each of a checker's models with its fit."""
    return [{"model": m, **fit(c, m, hw, slow_ok)} for m in c.models] or [{"model": None, **fit(c, None, hw, slow_ok)}]


def best(hw: dict, slow_ok: bool) -> dict[str, str | None]:
    """The checkers picked by default: per family, the best one that runs at full speed here, with the best of its
    models that does ({checker id: model id or None})."""
    out: dict[str, str | None] = {}
    taken: set[str] = set()
    for c in ALL:
        if c.family in taken:
            continue
        ok = [x for x in models(c, hw, slow_ok) if x["ok"] and not x["slow"]]
        if ok:
            out[c.id] = ok[0]["model"].id if ok[0]["model"] else None
            taken.add(c.family)
    return out
