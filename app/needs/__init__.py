"""What something needs to work (an extension, what is open in one), said in one language, and what of it is missing
here. Who needs says only what; how it is got (Download, Install, restored from the archive, the engine updated) is
ComfyShelf's, the same for all (the page's Needs, NeededFiles).

A need is one of these, each a file here named as its key; a new kind is a new file:

    {"model": "file.safetensors", "folder": "text_encoders", "url": "https://..."}    a model file (model.py)
    {"template": "shelf/Video/h3.json", "values": {...}}      all a template's jobs use, with these settings (template.py)
    {"nodes": ["SomeNode", ...]}                              nodes of the engine, whatever pack they come in (nodes.py)
    {"any": [need, ...]}                                      one of these: the first that lacks least is asked for (any.py)
    {"all": [need, ...]}                                      every one (all.py)

An extension's manifest has them by name, each with what it is for, and whether it works without:

    "needs": {"writing": {"for": "Writing the scenes", "optional": true, "any": [{"model": ...}, {"model": ...}]}}
"""
from __future__ import annotations

import importlib
import pkgutil

KINDS = {m.name: importlib.import_module(f"{__name__}.{m.name}").missing for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")}


class Wrong(ValueError):
    """A need that is not written as one, with a sentence for who wrote it."""


def missing(need: dict) -> list[dict]:
    """What of a need is not here: {name, url, where} each (what the page's lists of missing files take). None missing:
    it is met."""
    kinds = [k for k in KINDS if isinstance(need, dict) and k in need]
    if len(kinds) != 1:
        raise Wrong(f"A need has one of {', '.join(sorted(KINDS))}.")
    return KINDS[kinds[0]](need[kinds[0]], need)


def of_extension(id: str) -> dict[str, dict]:
    """An extension's needs, by name, as its manifest has them."""
    from .. import extensions
    e = next((e for e in extensions.every() if e.id == id), None)
    return e.needs if e else {}


def named(name: str) -> dict:
    """A need by its name: movies:writing."""
    id, _, which = name.partition(":")
    need = of_extension(id).get(which)
    if need is None:
        raise Wrong(f"There is no need called {name}.")
    return need


def together(needs: list[dict]) -> list[dict]:
    """What is missing of several, each thing once."""
    out: dict[tuple, dict] = {}
    for n in needs:
        for m in missing(n):
            out.setdefault((m["name"], m["where"]), m)
    return list(out.values())
