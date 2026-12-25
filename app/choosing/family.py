"""The workflows of a model's family: the image's own first, then the family's recipes on the shelf, then a file of
yours opened from ComfyUI's workflows folder. What New task uses unless a template was asked for."""
from __future__ import annotations

from dataclasses import replace

from .. import families, loading, media, users
from .. import shelf as shelf_mod
from ..anatomy import Anatomy
from ._base import FILE, NO_WORKFLOW, OWN, Ask, GenError, Offered, Way, is_own, is_video, loras_in
from .template import _way, customs

ORDER = 100  # asked last: it takes whatever no other origin does


def takes(ask: Ask) -> bool:
    return True


def offer(ask: Ask) -> Offered:
    if isinstance(ask.row, dict) and ask.row.get(NO_WORKFLOW):
        raise GenError("This file has no ComfyUI workflow to start from.")
    o, s = ask.offer, ask.offer.source(ask.row)
    model = o.here(ask.model or s.anatomy.model_file)
    family = o.family_of(model) or s.anatomy.family
    if family not in families.FAMILIES and family != s.anatomy.family:
        family = s.anatomy.family  # a model of no known family: it can only go into the image's own workflow
    kind = o.files[model][2] if model in o.files else None
    ways = [replace(w, needs=loras_in(families.recipe(family, w.name)) if w.name in families.recipes(family) else frozenset()) for w in o.flows(family)]
    order = o.traits.recipes(model, family, [w.name for w in ways])  # Flux schnell's, Z-Image base's... first
    ways.sort(key=lambda w: order.index(w.name))
    if family == s.anatomy.family:
        # an enhanced image: its generation is its own workflow (Then enhance repeats the steps, when asked)
        own = Way(OWN, graph=s.generation or s.graph, label=f"This {'video' if is_video(ask.row) else 'image'}'s generation" if s.generation else None)
        ways.insert(0, own)
        if own.graph:  # the window keeps to what its source is: a video is offered no picture workflow, and back
            makes = media.kind_of_graph(own.graph)
            ways = [w for w in ways if w is own or not w.graph or media.kind_of_graph(w.graph) == makes]
    warning = None
    if ask.name and ask.name.startswith(FILE) and ask.shelf and ask.shelf.root and users.is_root():  # opened by you (root's own folder)
        way, warning = _opened(ask, family)
        ways.append(way)
    for w in ways:  # a workflow that cannot load this kind of model file (loading.py)
        a = w.anatomy
        if not w.error and kind and a and a.loader and not loading.can_load(a.nodes[a.loader.node]["class_type"], kind):
            w.error = f"for {shelf_mod.KIND_LABEL[a.loader_kind]}"
    pick = next((w for w in ways if w.name == ask.name), None) or _best(ways, kind, ask.prefer_shelf)
    if s.graph and family:  # your own workflows that make the same from words alone, below ours: used when asked for, never by themselves
        kind_made = "t2v" if media.kind_of_graph(s.generation or s.graph) == "videos" else "t2i"
        mine = customs(ask, kind_made, family)
        if (asked := next((w for w in mine if w.name == ask.name), None)):
            pick = _way(ask, asked.name)
            mine[mine.index(asked)] = pick
        ways += mine
    problem = None if pick else f"no {families.label(family)} workflow" + ("" if ask.shelf and ask.shelf.root else ": set COMFYUI_DIR")
    return Offered(model, family, ways, pick, problem, warning)


def _best(ways: list[Way], kind: str | None, prefer_shelf: bool) -> Way | None:
    usable = [w for w in ways if not w.error]
    # a workflow made for this kind of file first (an all-in-one checkpoint: the one that loads checkpoints)
    usable.sort(key=lambda w: bool(kind and w.anatomy and w.anatomy.loader_kind != kind))
    if prefer_shelf and len(usable) > 1 and is_own(usable[0].name):
        usable.sort(key=lambda w: is_own(w.name))
    return next(iter(usable or ways), None)


def _opened(ask: Ask, family: str | None) -> tuple[Way, str | None]:
    """The file asked for, and a warning about it. It must be for this family."""
    w = shelf_mod.open_file(ask.shelf, ask.name[len(FILE):])
    way = Way(ask.name, graph=w["graph"], error=w["error"])
    its = Anatomy(w["graph"]).family if w["graph"] else family
    if its in families.FAMILIES and its != family:
        way.error = f"This workflow is for {families.label(its)}. The model is {families.label(family)}."
    elif its not in families.FAMILIES:
        return way, f"ComfyShelf could not tell which family this workflow is for. Check that the workflow is for {families.label(family)}."
    return way, None
