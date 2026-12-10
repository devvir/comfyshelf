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

__all__ = ["ALL", "BY_ID", "Found", "Source", "guess_folder", "search", "token_for"]


def _load() -> list[Source]:
    mods = [importlib.import_module(f"{__name__}.{m.name}") for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")]
    return sorted((m.SOURCE for m in mods if hasattr(m, "SOURCE")), key=lambda s: (s.rank, s.id))


ALL: list[Source] = _load()
BY_ID = {s.id: s for s in ALL}


def host_of(url: str) -> str:
    """The site an https address is at, as the request will reach it ('' when it is not one). Read the way the
    download reads it: an address made to look like a site's (https://other.example?.civitai.com/) is the other's."""
    import urllib.parse
    try:
        p = urllib.parse.urlsplit(url)
        return (p.hostname or "").lower() if p.scheme == "https" else ""
    except ValueError:
        return ""


def at(host: str, site: str) -> bool:
    """Is host the site, or a part of it (cdn.site)?"""
    return bool(host) and (host == site or host.endswith("." + site))


def keyed(url: str) -> Source | None:
    """The source a download comes from, when it is one that takes an account key (its setting: comfy.tokens.<token>)."""
    host = host_of(url)
    return next((s for s in ALL if s.token and any(at(host, h) for h in s.hosts)), None)


def token_for(url: str) -> str:
    """The account key to send with a download from url (the settings' key of the source it's from), or ''."""
    from .. import prefs
    host = host_of(url)
    s = next((s for s in ALL if s.token and any(at(host, h) for h in s.hosts)), None)
    return (prefs.get(f"comfy.tokens.{s.token}") or "") if s else ""


def search(q: str, enabled: list[str] | None = None, limit: int = 40) -> dict:
    """{found: [Found as dicts], failed: {source: why}, labels: {source: its name}}: every enabled source's finds for q, most popular first
    within each source, sources interleaved."""
    sources = [s for s in ALL if enabled is None or s.id in enabled]
    covered = {c for s in sources for c in s.covers}
    sources = [s for s in sources if s.id not in covered]   # a twin with all its finds is asked instead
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
