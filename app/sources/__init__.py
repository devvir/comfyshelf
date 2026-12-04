"""Where models are found: one module per source (ComfyUI-Manager's list, Hugging Face, Civitai...), each with a
SOURCE. A new source is a new file here: it shows up in the settings (which sources to search) and in searches.

A source's search(q, limit) returns Found models; search() asks every enabled source at once and merges what
they found, a source that fails or is slow costing its results only (named in `failed`)."""
from __future__ import annotations

import importlib
import pkgutil
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import asdict

from ._base import TIMEOUT, Found, Source, guess_folder

__all__ = ["ALL", "BY_ID", "Found", "Source", "guess_folder", "search"]


def _load() -> list[Source]:
    mods = [importlib.import_module(f"{__name__}.{m.name}") for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")]
    return sorted((m.SOURCE for m in mods if hasattr(m, "SOURCE")), key=lambda s: (s.rank, s.id))


ALL: list[Source] = _load()
BY_ID = {s.id: s for s in ALL}


def search(q: str, enabled: list[str] | None = None, limit: int = 40) -> dict:
    """{found: [Found as dicts], failed: {source: why}, labels: {source: its name}}: every enabled source's finds for q, most popular first
    within each source, sources interleaved."""
    sources = [s for s in ALL if enabled is None or s.id in enabled]
    found: dict[str, list[Found]] = {}
    failed: dict[str, str] = {}
    pool = ThreadPoolExecutor(max_workers=max(1, len(sources)))
    futures = {pool.submit(s.search, q, limit): s for s in sources}
    done, late = wait(futures, timeout=TIMEOUT + 5)
    pool.shutdown(wait=False)  # a late source finishes on its own; its results are dropped
    for f in late:
        failed[futures[f].id] = "no answer in time"
    for f in done:
        s = futures[f]
        try:
            found[s.id] = [dict(asdict(x), source=s.id) for x in f.result()]  # type: ignore[misc]
        except Exception as e:  # noqa: BLE001 - one source failing costs its results only
            failed[s.id] = str(getattr(e, "reason", e))[:200]
    merged, seen = [], set()
    for i in range(limit):
        for s in sources:
            xs = found.get(s.id, [])
            if i < len(xs) and xs[i]["url"] not in seen:
                seen.add(xs[i]["url"])
                merged.append(xs[i])
    return {"found": merged[:limit], "failed": failed, "labels": {s.id: s.label for s in sources}}
