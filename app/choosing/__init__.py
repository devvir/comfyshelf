"""Which workflow a task uses: New task's window, a batch and what queues them all ask choose(), and get the same
answer whatever the workflow comes from.

Workflows come from origins, one file each in this folder, found by name: the image's own and its family's recipes
(family.py), a template (template.py). An origin says which requests are its own (takes) and which workflows there are
for the model, with the one to use (offer). Everything after that is done here, once: the model's other files, the text
encoders and VAEs chosen, what is missing and where to get it. A new origin is a new file."""
from __future__ import annotations

import functools
import importlib
import pkgutil

from .. import comfy
from ..anatomy import Anatomy
from ..shelf import Shelf
from ._base import FILE, LISTS, NO_WORKFLOW, OWN, Ask, Choice, GenError, Offer, Offered, Source, Way, base_name, companions, is_own, is_video

__all__ = ["FILE", "LISTS", "NO_WORKFLOW", "OWN", "Choice", "GenError", "Offer", "Source", "Way", "base_name", "choose", "is_own", "is_video"]


@functools.cache
def _origins() -> list:
    found = [importlib.import_module(f"{__name__}.{m.name}") for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")]
    return sorted(found, key=lambda m: m.ORDER)


def choose(c, row, client: comfy.Client, shelf: Shelf | None, model: str | None = None, name: str | None = None,
           prefer_shelf: bool = False, offer: Offer | None = None, origin: str | None = None, listing: bool = False) -> Choice:
    """The model and workflow of a task. model, name: those picked, if any. prefer_shelf: a recipe rather than the
    image's own workflow. origin: the workflow the window first opened with.
    listing: for the window, which shows the user's own workflows to choose from too."""
    ask = Ask(c, row, client, shelf, model, name, prefer_shelf, origin, offer or Offer(c, client, shelf), listing)
    return _ready(ask, next(o for o in _origins() if o.takes(ask)).offer(ask))


def _ready(ask: Ask, got: Offered) -> Choice:
    """The workflow to use, made ready for the model."""
    o, way, model = ask.offer, got.pick, got.model
    out = Choice(model, got.family, way.name if way else got.name or "", None, None, loader=o.files[model][0] if model in o.files else None,
                 workflows=[{"name": w.name, "error": w.error, "label": w.label, "custom": w.custom} for w in got.ways], own=bool(way and is_own(way.name)),
                 problem=got.problem, warning=got.warning)
    if way is None:
        return out
    out.graph, out.anatomy, out.parts, out.upload, out.needs = way.graph, way.anatomy, way.parts, way.upload, way.needs
    a = way.anatomy
    if way.problem or way.error:
        out.problem = way.problem or f"{way.name.removeprefix(FILE)}: {way.error}"
    elif out.own:  # as the image was made; with another model, its other passes' files too
        if model and a.loader and model != a.model_file and (g := companions(way.graph, a, model, ask.client)) is not way.graph:
            out.graph, out.anatomy = g, Anatomy(g)
    else:
        out.graph, out.anatomy, out.missing = o.ready(way, model)
        if way.links is not None:
            out.missing = _with_links(way, model, o, out.missing)
    return out


def _with_links(way: Way, model: str | None, o: Offer, missing: list[dict]) -> list[dict]:
    """The missing files with where the workflow says to get them. The model is one of them: a workflow that says
    where its files are can be picked before any is here."""
    loader = way.anatomy.loader
    if model and o.files and model not in o.files and loader:
        missing = [{"node": loader.node, "key": loader.key, "file": model, "kind": "model", "folder": None, "url": None, "have": []}, *missing]
    return [m if m.get("url") or m["file"] not in way.links else {**m, "url": way.links[m["file"]].get("url"), "folder": way.links[m["file"]].get("directory")}
            for m in missing]

