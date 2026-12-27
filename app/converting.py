"""What a template makes from what, told by its nodes, and the templates New task opens for a kind of thing (image to
video, text to video...), ours and yours, by family. Convert to video, in a picture's menu, opens New task for image
to video on a family's models ("kind:i2v?family=wan"); each picture goes in the template's picture input
(choosing/template.py)."""
from __future__ import annotations

import copy
import json
import os
import time

from . import db, kinds, media, templates, traits
from .media import IMAGE_IN, VIDEO_IN, VIDEO_OUT  # noqa: F401 (the tables are media's; named here too)

KIND = "kind:"          # New task opened for a kind alone ("kind:i2v"): the best template of that kind, any family (by_kind)
TEMPLATE = "template:"  # New task's workflow name for a template: "template:<path>" (templates.file), or
FAMILY = "?family="    # "kind:i2v?family=wan": that kind's window, starting on a family's models (Convert to video)
PARTS = "?parts="       # "template:<path>?parts=N" for one made in as many parts as chosen (its shelf's choose_parts)

_types = media.node_types
KINDS: dict[str, str] = {}  # what is made from what, as the windows name it: {"t2i": "Text to image", "i2v": "Image to video"...}


def _kinds_now() -> None:
    """Every "from to" the kinds of file there are allow (kinds.py: a kind an extension adds has its letter too), the
    usual ones first, in the order the windows list them."""
    have = [k for k in kinds.all() if k.letter]
    names = {"t": "Text", **{k.letter: k.one[:1].upper() + k.one[1:] for k in have}}
    first = ["t2i", "i2i", "t2v", "i2v", "v2v"]
    every = first + [f"{a}2{k.letter}" for k in have for a in names if f"{a}2{k.letter}" not in first]
    KINDS.clear()
    KINDS.update({key: f"{names[key[0]]} to {by.one}" for key in every if (by := kinds.by_letter(key[-1])) and key[0] in names})


kinds.on_change(_kinds_now)


def kind_of(wf: dict) -> str:
    """What a workflow (a file or a job) makes from what: t2i, i2i, t2v, i2v or v2v, told by its nodes: a video
    loaded, else a picture loaded, else nothing; a video saved, else a picture. A job's picture made from noise is
    text to image whatever picture guides it (a ControlNet's: made.from_text). The one answer: the Queue's task
    names, New task's kind and the templates' all read it."""
    types = _types(wf)
    out, into = kinds.made_letter(types), kinds.read_letter(types)
    if (into, out) == ("i", "i") and not isinstance(wf.get("nodes"), list):
        from .made import from_text
        if from_text(wf):
            into = "t"
    return f"{into}2{out}"


def own_model(wf: dict) -> str | None:
    """A template's own model: the file its first model loader loads (checkpoint, diffusion model, GGUF)."""
    return next(iter(own_models(wf)), None)


def nodes_of(wf: dict) -> list[dict]:
    """Every node of a workflow file, its subgraphs' too."""
    return [*(wf.get("nodes") or []), *(n for s in (wf.get("definitions") or {}).get("subgraphs") or [] for n in s.get("nodes") or [])]


def without(wf: dict, ids: set, defs) -> dict:
    """The workflow without these nodes (of its top level), nor those that cannot work without what they gave."""
    from . import canvas
    wf, gone = copy.deepcopy(wf), set(ids)
    links = canvas._links(wf)
    while True:
        cut = {k for k, l in links.items() if l["origin_id"] in gone or l["target_id"] in gone}
        lost = set()
        for n in wf["nodes"]:
            must = ((defs(n.get("type")) or {}).get("input") or {}).get("required") or {}
            if n["id"] not in gone and any(x.get("link") in cut and x.get("name") in must for x in n.get("inputs") or []):
                lost.add(n["id"])
        if not lost:
            break
        gone |= lost
    wf["nodes"] = [n for n in wf["nodes"] if n["id"] not in gone]
    wf["links"] = [l for l in wf.get("links") or [] if (l[0] if isinstance(l, list) else l["id"]) not in cut]
    for n in wf["nodes"]:
        for x in n.get("inputs") or []:
            if x.get("link") in cut:
                x["link"] = None
        for x in n.get("outputs") or []:
            x["links"] = [k for k in x.get("links") or [] if k not in cut]
    return wf


def own_models(wf: dict) -> list[str]:
    """Every file a workflow's model loaders load, in order."""
    out = []
    from .families import MODEL_LOADERS
    loaders = {cls for cls, _key, _kind in MODEL_LOADERS}
    if isinstance(wf.get("nodes"), list):
        for n in nodes_of(wf):
            vals = n.get("widgets_values")
            if n.get("type") in loaders and isinstance(vals, list) and vals and isinstance(vals[0], str):
                out.append(vals[0])
        return out
    for n in wf.values():
        if isinstance(n, dict) and n.get("class_type") in loaders:
            v = next((v for k, v in (n.get("inputs") or {}).items() if k in ("ckpt_name", "unet_name")), None)
            if isinstance(v, str):
                out.append(v)
    return out


def made_for(model: str, among: list[dict]) -> str | None:
    """The template among these ({path}) whose own model is this file, in any precision (FastH3's own template for
    FastH3): None when none is."""
    from .families import form_key
    key = form_key(model)
    for t in among:
        f = templates.file(t["path"])
        try:
            wf = json.loads(f.read_text()) if f else None
        except (OSError, ValueError):
            continue
        own = own_model(wf) if isinstance(wf, dict) else None
        if own and form_key(own) == key:
            return t["path"]
    return None


SOUND_IN = {"LoadAudio", "VHS_LoadAudio", "VHS_LoadAudioUpload"}  # a sound file the user gives (a voice, a song)


def needs_a_sound(wf: dict) -> bool:
    """Whether the workflow loads a sound file (a voice, a song): New task then has a field for the file."""
    return any(t in SOUND_IN for t in _types(wf))


def sounds_in(graph: dict) -> list[tuple[dict, str]]:
    """A job's nodes that load a sound file, each with the input that names the file."""
    return [(n, "audio" if "audio" in (n.get("inputs") or {}) else "audio_file") for n in (graph or {}).values()
            if isinstance(n, dict) and n.get("class_type") in SOUND_IN]


def usable(wf: dict) -> bool:
    """Whether New task can fill in all a workflow needs: at most one picture (the one it opens from), at most one
    sound (its Sound field), no video, and no mask painted on the picture (Inpaint's: that is done on the canvas)."""
    types = _types(wf)
    return (sum(t in IMAGE_IN for t in types) <= 1 and not any(t in VIDEO_IN for t in types)
            and sum(t in SOUND_IN for t in types) <= 1 and not _painted(wf))


def _painted(wf: dict) -> bool:
    """A mask is read from the picture's own (LoadImage's second output): one must be painted on it first."""
    if not isinstance(wf.get("nodes"), list):
        return any(isinstance(v, list) and len(v) == 2 and v[1] == 1 and isinstance(wf.get(str(v[0])), dict)
                   and wf[str(v[0])].get("class_type") == "LoadImage" for n in wf.values() if isinstance(n, dict) for v in (n.get("inputs") or {}).values())
    subs = (wf.get("definitions") or {}).get("subgraphs") or []
    return any(n.get("type") == "LoadImage" and len(n.get("outputs") or []) > 1 and n["outputs"][1].get("links")
               for n in [*wf["nodes"], *(x for s in subs for x in s.get("nodes") or [])])


_kinds: tuple[float, object, dict[str, list[dict]]] = (0.0, None, {})  # when, from which database, what
KEEP = 60.0  # seconds the list by kind is good for


def _usual(wf: dict) -> bool:
    """Whether a template is the one its family is normally used with: its shelf says so (usual), or that a longer
    video is made from it (length)."""
    said = (wf.get("extra") or {}).get("shelf") or {}
    return bool(said.get("usual") or said.get("length"))


def _family(models: list[str], book) -> str | None:
    """The family of a template's models; None for two families' models, which a picker of one cannot offer."""
    made_with = {book.family(m)[0] for m in models}
    return made_with.pop() if len(made_with) == 1 else None


def family_of(path: str, c=None) -> str | None:
    """A template's family, by the models it loads."""
    f = templates.file(path)
    try:
        return _family(own_models(json.loads(f.read_text())), traits.Book(c)) if f else None
    except (OSError, ValueError):
        return None


def of_kind(kind: str, c=None) -> list[dict]:
    """The templates New task can open for a kind, ours and yours: {path, title, model, family}. Only those with a
    model (its family is what they are offered by), and not those that have a window of their own in the Enhance menu.
    Each family's usual one comes before its others. c: the database, for the families the user set."""
    global _kinds
    where = c and db._path
    if time.time() - _kinds[0] > KEEP or _kinds[1] != where:
        book = traits.Book(c)
        found: dict[str, list[dict]] = {}
        for g in templates.index():
            for t in g["templates"]:
                f = templates.file(t["path"])
                try:
                    wf = json.loads(f.read_text()) if f else None
                except (OSError, ValueError):
                    continue
                models = own_models(wf) if isinstance(wf, dict) else []
                model, family = (models[0] if models else None), _family(models, book)
                own_window = t.get("applies_to") and not ((wf.get("extra") or {}).get("shelf") or {}).get("also_kind")
                if family and not own_window and usable(wf):
                    found.setdefault(kind_of(wf), []).append({"path": t["path"], "title": t["title"], "model": model, "family": family, "usual": _usual(wf)})
        for ts in found.values():
            ts.sort(key=lambda t: not t["usual"])  # (the rest as they were)
        _kinds = (time.time(), where, found)
    return _kinds[2].get(kind, [])


def by_kind(kind: str, model: str | None, family: str | None, asked: str | None, files: list[str], c=None) -> tuple[dict | None, list[dict]]:
    """The template New task uses for a kind, and those it offers beside it (made for the same model, or its family's). model and family: the
    model picked, if one was; asked: the template picked, kept while it suits the model. With no model picked: the
    first template whose own model you have, else the first there is (its files are offered for download)."""
    from .families import form_key
    every = of_kind(kind, c)
    here = {form_key(f) for f in files}
    pick = next((t for t in every if t["path"] == asked), None)
    if not model:
        every = [t for t in every if t["family"] == family] if family else every
        pick = pick or next((t for t in every if form_key(t["model"]) in here), None) or next(iter(every), None)
        if not pick:
            return None, []
        model, family = pick["model"], pick["family"]
    mine = [t for t in every if t["family"] == family]
    # those made for this very model, if any; else (a model of your own) every one of its family, first those whose own
    # model is named most like it (LTX-2's for an LTX-2 model, not LTX-2.5's), the family's usual one where none is
    def alike(t: dict) -> int:
        return len(os.path.commonprefix([form_key(t["model"]), form_key(model)]))
    suits = [t for t in mine if form_key(t["model"]) == form_key(model)] or sorted(mine, key=alike, reverse=True)
    return pick if pick in suits else next(iter(suits), None), suits


def asked_kind(name: str) -> tuple[str, str | None]:
    """"kind:i2v?family=wan": (what is made from what, the family the window starts on; None: any)."""
    kind, _, family = name.removeprefix(KIND).partition(FAMILY)
    return kind, family or None


def families_of(kind: str, c=None) -> list[str]:
    """The families with a workflow of a kind, those that also make long videos first, then by name."""
    from . import families
    long: dict[str, bool] = {}
    for t in of_kind(kind, c):
        long[t["family"]] = long.get(t["family"], False) or length_of(TEMPLATE + t["path"]) is not None
    return sorted(long, key=lambda f: (not long[f], families.label(f).lower()))


def split(rest: str) -> tuple[str, int | None]:
    """A template's name after "template:": (its path, the parts chosen or None)."""
    path, _, n = rest.partition(PARTS)
    return path, int(n) if n.isdigit() else None


def parts_of(wf: dict, chosen: int | None) -> dict | None:
    """A template made in parts the user chooses (its shelf's choose_parts): {value, min, max, first, step, fps},
    the value the chosen one kept within its limits, else the template's own. None: not one."""
    meta = (wf.get("extra") or {}).get("shelf") or {}
    ch = meta.get("choose_parts")
    if not isinstance(ch, dict) or not meta.get("spec"):
        return None
    value = max(ch["min"], min(ch["max"], chosen or ch["default"]))
    return {**ch, "value": value}


_ways: tuple[float, dict[str, dict]] = (0.0, {})


def length_of(name: str) -> dict | None:
    """The ways to a video's length, for a template that has two: made in one go, or in parts by another template (its
    shelf's length: {one_go: the seconds one go is good for, parts: that template}). {way: "one_go" or "parts", the
    one this template is; one_go, parts: each one's name; most: seconds; in_parts: parts_of the other}. None: one way."""
    global _ways
    if not name.startswith(TEMPLATE):
        return None
    if time.time() - _ways[0] > KEEP:
        found: dict[str, dict] = {}
        for g in templates.index():
            for t in g["templates"]:
                try:
                    said = ((json.loads(templates.file(t["path"]).read_text()).get("extra") or {}).get("shelf") or {}).get("length")
                    if not said:
                        continue
                    other = t["path"].rsplit("/", 1)[0] + f"/{said['parts']}.json"
                    both = {"one_go": TEMPLATE + t["path"], "parts": TEMPLATE + other, "most": said["one_go"], "in_parts": parts_of(read(other), None)}
                except (OSError, ValueError, KeyError, AttributeError):
                    continue
                found[t["path"]], found[other] = {"way": "one_go", **both}, {"way": "parts", **both}
        _ways = (time.time(), found)
    return _ways[1].get(split(name[len(TEMPLATE):])[0])


def workflow(rest: str, defs) -> tuple[dict, dict | None]:
    """A template's workflow as New task uses it: built again in the parts chosen, when it is one made in parts the
    user chooses (its own spec, a few milliseconds). (workflow, parts as parts_of says)."""
    path, chosen = split(rest)
    wf = read(path)
    parts = parts_of(wf, chosen)
    if parts and parts["value"] != parts["default"]:
        from tools import templates as builder  # the shipped template's own spec (its shelf names it)
        wf = builder.build(wf["extra"]["shelf"]["spec"], defs, parts=parts["value"])[1]
    return wf, parts


def read(path: str) -> dict:
    """A template's workflow file, for New task. ValueError: not one, or one that needs what New task has no place for."""
    if path.startswith("saved:"):  # one of the user's own (saved.py)
        from . import saved
        wf = saved.read(path)
    else:
        f = templates.file(path)
        if f is None:
            raise ValueError("That template no longer exists.")
        wf = json.loads(f.read_text())
    if not usable(wf):
        raise ValueError("That template needs more than New task can give it. Open the template on the Canvas.")
    return wf
