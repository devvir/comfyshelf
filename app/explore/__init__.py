"""The Explorer: models browsed where they are published, one module per site (Civitai, Hugging Face), each with
a SITE. A new site is a new file here: it shows up in the Explorer with its own filters.

A site answers three things, all in the same shapes whatever the site calls them:
  browse(q, type, base, sort, period, after, adult) -> {"items": [card], "next": where to go on, or None}
  model(id, adult)                                  -> a model: its versions, each with files, trigger words, pictures
  examples(version, adult)                          -> pictures made with a version, with their prompt and settings
  details(id, adult)                                -> one picture with its prompt and settings (optional: where lists leave them out)

Files know where they would go in the models folder and whether they are there already (by name)."""
from __future__ import annotations

import importlib
import pkgutil

from ._base import Site, installed, mark  # noqa: F401


def _load() -> list[Site]:
    mods = [importlib.import_module(f"{__name__}.{m.name}") for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")]
    return sorted((m.SITE for m in mods if hasattr(m, "SITE")), key=lambda s: (s.rank, s.id))


ALL: list[Site] = _load()
BY_ID = {s.id: s for s in ALL}


def may_fetch(url: str, adult: bool) -> bool:
    """Is this download one of a site's own (the Explorer downloads nothing else)?"""
    from .. import sources
    host = sources.host_of(url)
    return any(sources.at(host, h) for s in ALL for h in s.hosts(adult))
