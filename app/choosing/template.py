"""Templates (converting.py), asked for in one of two ways: by name ("template:<path>", a menu entry), where the window
keeps to that template's family, or for a kind ("kind:t2v", the + button), where every family is open and the best
template for the model is used."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from .. import canvas, comfymeta, converting, defaults, families, kinds, saved, templates
from ..anatomy import Anatomy
from ._base import Ask, Offered, Way, loras_in

ORDER = 10
KIND, TEMPLATE = converting.KIND, converting.TEMPLATE


def takes(ask: Ask) -> bool:
    if is_custom(ask.name) and ask.origin and not ask.origin.startswith((KIND, TEMPLATE)):
        return False  # picked in the window of an image's own family: that window keeps its list (family.py)
    return bool(ask.name and ask.name.startswith((KIND, TEMPLATE))) or bool(not ask.name and _kind(ask))


def is_custom(name: str | None) -> bool:
    """One of the user's own saved workflows (saved.py)."""
    return bool(name and name.startswith(TEMPLATE + saved.SAVED))


def customs(ask: Ask, kind: str, family: str | None, way: Way | None = None) -> list[Way]:
    """The user's own workflows for a kind and a family, offered below ours. way: the one being used, if it is one."""
    if not ask.listing:
        return [way] if way and way.custom else []
    return [way if way and way.name == TEMPLATE + w["path"] else Way(TEMPLATE + w["path"], label=w["title"], custom=True)
            for w in saved.of(ask.c, ask.offer.defs.get, kind, family)]


def _kind(ask: Ask) -> str | None:
    """The kind the window was opened for, if it was."""
    return next((converting.asked_kind(x)[0] for x in (ask.name, ask.origin) if x and x.startswith(KIND)), None)


def _starts_on(ask: Ask) -> str | None:
    """The family the window was opened on, if it was."""
    return next((converting.asked_kind(x)[1] for x in (ask.name, ask.origin) if x and x.startswith(KIND)), None)


def _first_model(ask: Ask, kind: str, family: str) -> str | None:
    """The model a window opened on a family starts with: your default for it, else the usual template's own if you have
    it, else one of yours of that family that makes this kind. None: the template's own, offered for download."""
    o, files = ask.offer, list(ask.offer.files)
    yours = defaults.chosen(ask.c).get((family, kind))
    if yours and families.present(yours, files):
        return yours
    here = {families.form_key(f) for f in files}
    if any(families.form_key(t["model"]) in here for t in converting.of_kind(kind, ask.c) if t["family"] == family):
        return None
    mine = [f for f in files if (own := o.traits.of(f)).family == family and kind in own.kinds and own.half != "low"]
    return min(mine, key=str.casefold, default=None)


def _path(name: str | None) -> str | None:
    return converting.split(name[len(TEMPLATE):])[0] if name and name.startswith(TEMPLATE) else None


def offer(ask: Ask) -> Offered:
    o, kind = ask.offer, _kind(ask)
    if not kind:
        way = _way(ask, ask.name if is_custom(ask.name) else for_model(ask.name, ask.model, ask.origin, ask.c))
        ways = [way]
        if way.graph:
            first = _path(ask.origin)
            if way.custom and first and not is_custom(ask.origin):  # the window's own template, to go back to
                ways = [Way(ask.origin, label=_title(first))]
            ways += [w for w in customs(ask, converting.kind_of(way.graph), way.anatomy.family, way) if w not in ways]
    else:
        family, model = o.family_of(ask.model) or None, ask.model
        if not model and (family := _starts_on(ask)):
            model = _first_model(ask, kind, family)
        ask = replace(ask, model=model)
        pick, suit = converting.by_kind(kind, model, family, _path(ask.name), list(o.files), ask.c)
        if not pick and (mine := customs(ask, kind, family)):  # no template of ours, and one of yours: that one
            way = _way(ask, ask.name if any(w.name == ask.name for w in mine) else mine[0].name)
            return Offered(ask.model, family, [way if w.name == way.name else w for w in mine], way)
        if not pick:
            who = families.label(family) if family else "any model"
            return Offered(ask.model, family, [], None, name=KIND + kind,
                           problem=f"ComfyShelf has no {converting.KINDS.get(kind, kind).lower()} workflow for {who}.")
        if is_custom(ask.name) and (not ask.listing or any(w.name == ask.name for w in customs(ask, kind, family or pick["family"]))):
            way = _way(ask, ask.name)
        else:
            way = _way(ask, ask.name if pick["path"] == _path(ask.name) else TEMPLATE + pick["path"])
        ways = [way if TEMPLATE + t["path"] == way.name.split(converting.PARTS)[0] else Way(TEMPLATE + t["path"], label=t["title"]) for t in suit]
        ways += customs(ask, kind, family or pick["family"], way)
    if way.problem:
        return Offered(ask.model, None, ways, way)
    model, own = ask.model, way.anatomy.model_file
    if not model and own and o.files:  # none picked: your default for its family and kind, else the template's own (defaults.py)
        model = defaults.for_slot(ask.c, own, list(o.files))
    return Offered(o.here(model or own), way.anatomy.family, ways, way)


def _way(ask: Ask, name: str) -> Way:
    """A template, or a workflow of the user's, as a task uses it, with the picture it starts from in its picture input."""
    way = Way(name, custom=is_custom(name))
    what = "workflow" if way.custom else "template"
    try:
        wf, way.parts = converting.workflow(name[len(TEMPLATE):], ask.offer.defs.get)
        way.label = saved.title(_path(name)) if way.custom else _title(_path(name), wf)
        graph = saved.job(wf, ask.offer.defs.get)
        Anatomy(graph)
    except comfymeta.ParseError:
        way.problem = f"New task cannot change this {what}. Open the {what} on the Canvas."
        return way
    except (ValueError, canvas.CanvasError) as e:
        way.problem = str(e)
        return way
    pictures = [n for n in graph.values() if n.get("class_type") in converting.IMAGE_IN]
    if pictures and not (way.custom and converting.kind_of(graph).startswith("t")):  # (a picture that only guides it stays the workflow's own)
        row = ask.row
        path = Path(row["path"]) if "path" in row.keys() and row["path"] else None  # a task (a job, no file yet) has none
        if not row["id"] or path is None or kinds.id_of(path) != kinds.DEFAULT:
            way.problem = (f"This {what} starts from an image. Press + and choose Image or video, then choose the workflow under More settings."
                           if way.custom else "This template works on pictures.")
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


def _title(path: str, wf: dict | None = None) -> str:
    """What a template calls itself, else its file's name."""
    try:
        wf = wf or converting.read(path)
    except (OSError, ValueError):
        wf = {}
    return ((wf.get("extra") or {}).get("shelf") or {}).get("title") or Path(path).stem.replace("_", " ")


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
