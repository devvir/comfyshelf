"""Templates (converting.py), asked for in one of two ways: by name ("template:<path>", a menu entry), where the window
keeps to that template's family, or for a kind ("kind:t2v", the + button), where every family is open and the best
template for the model is used."""
from __future__ import annotations

import random
from pathlib import Path

from .. import canvas, comfymeta, converting, defaults, families, media, templates
from ..anatomy import Anatomy
from ._base import Ask, Offered, Way, loras_in

ORDER = 10
KIND, TEMPLATE = converting.KIND, converting.TEMPLATE


def takes(ask: Ask) -> bool:
    return bool(ask.name and ask.name.startswith((KIND, TEMPLATE))) or bool(not ask.name and _kind(ask))


def _kind(ask: Ask) -> str | None:
    """The kind the window was opened for, if it was."""
    return next((x[len(KIND):] for x in (ask.name, ask.origin) if x and x.startswith(KIND)), None)


def _path(name: str | None) -> str | None:
    return converting.split(name[len(TEMPLATE):])[0] if name and name.startswith(TEMPLATE) else None


def offer(ask: Ask) -> Offered:
    o, kind = ask.offer, _kind(ask)
    if not kind:
        way = _way(ask, for_model(ask.name, ask.model, ask.origin, ask.c))
        ways = [way]
    else:
        family = o.family_of(ask.model) or None
        pick, suit = converting.by_kind(kind, ask.model, family, _path(ask.name), list(o.files), ask.c)
        if not pick:
            who = families.label(family) if family else "any model"
            return Offered(ask.model, family, [], None, name=KIND + kind,
                           problem=f"ComfyShelf has no {converting.KINDS.get(kind, kind).lower()} workflow for {who}.")
        way = _way(ask, ask.name if pick["path"] == _path(ask.name) else TEMPLATE + pick["path"])
        ways = [way if t is pick else Way(TEMPLATE + t["path"], label=t["title"]) for t in suit]
    if way.problem:
        return Offered(ask.model, None, ways, way)
    model, own = ask.model, way.anatomy.model_file
    if not model and own and o.files:  # none picked: your default for its family and kind, else the template's own (defaults.py)
        model = defaults.for_slot(ask.c, own, list(o.files))
    return Offered(o.here(model or own), way.anatomy.family, ways, way)


def _way(ask: Ask, name: str) -> Way:
    """A template as a task uses it, with the picture it starts from in its picture input."""
    way = Way(name)
    try:
        wf, way.parts = converting.workflow(name[len(TEMPLATE):], ask.offer.defs.get)
        way.label = ((wf.get("extra") or {}).get("shelf") or {}).get("title") or Path(name).stem.replace("_", " ")
        graph = canvas.to_api(wf, ask.offer.defs.get, random.Random(0))
        Anatomy(graph)
    except comfymeta.ParseError:
        way.problem = "New task cannot change this template. Open the template on the Canvas."
        return way
    except (ValueError, canvas.CanvasError) as e:
        way.problem = str(e)
        return way
    pictures = [n for n in graph.values() if n.get("class_type") in converting.IMAGE_IN]
    if pictures:
        row = ask.row
        path = Path(row["path"]) if "path" in row.keys() and row["path"] else None  # a task (a job, no file yet) has none
        if not row["id"] or path is None or media.is_video(path):
            way.problem = "This template works on pictures."
            return way
        from ..inpaint import upload_name  # inpaint uses New task
        way.upload = (str(path), upload_name(row["sha256"], path))
        for n in pictures:
            n["inputs"]["image"] = way.upload[1]
    way.graph = graph
    if templates.ours(_path(name)):  # (a template of the user's: nothing says what its LoRAs are for)
        way.needs = loras_in(graph)
    way.links = {m.get("name"): m for n in converting.nodes_of(wf) for m in (n.get("properties") or {}).get("models") or [] if isinstance(m, dict)}
    return way


def for_model(name: str, model: str | None, origin: str | None, c=None) -> str:
    """The template to use for a model picked in a template's window: this one, unless it was made for another model
    and one was made for this one (the window's first template first, then the others of its kind): FastH3 picked
    in MiniMax H3's window opens FastH3's template, and the base model back brings back the first."""
    path, first = _path(name), _path(origin)
    try:
        wf = converting.read(path)
        own = converting.own_model(wf)
    except (OSError, ValueError):
        return name
    if not model or not own or families.form_key(own) == families.form_key(model):
        return name
    found = converting.made_for(model, [{"path": first}] if first else []) or converting.made_for(model, converting.of_kind(converting.kind_of(wf), c))
    if found:
        return TEMPLATE + found
    ways = converting.length_of(name)
    if ways and first in (_path(ways["one_go"]), _path(ways["parts"])):
        return name  # the longer or shorter way of the window's own template, picked by its length
    # none made for this model: the window's first template, if another model brought this one (a template here
    # changes only with the model). Staying would keep a template made for that model, which may load another kind
    # of file (a checkpoint's template, then a diffusion model picked).
    return origin if first and first != path else name
