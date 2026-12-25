"""The workflows a user saved from the Canvas, as New task offers them: under Custom, below ours, in the same form. Each
user has their own, seen by no one else. A saved workflow is asked for as a template is ("template:saved:<path>",
converting.py), and is used
when it is asked for by name, or when ComfyShelf has no workflow of its own for the model."""
from __future__ import annotations

import hashlib
import json
import random
import threading
import time
from collections import OrderedDict

from . import canvas, comfy, converting, db, traits, users

SAVED = "saved:"
FOLDER = "workflows"  # in the engine's user folder, as ComfyUI keeps them: root's own
KEEP = 20.0  # seconds: New task asks with each change (forget, once one is saved from here)
_kept: OrderedDict[tuple, tuple[float, list[dict]]] = OrderedDict()  # (folder, database) -> (when, what)
_made: OrderedDict[str, str] = OrderedDict()  # a workflow's content -> its kind
_lock = threading.Lock()


def folder() -> str:
    """Where the request's user keeps their saved workflows: each user their own, seen by no one else. A saved
    workflow is the most personal thing there is (the exact prompt, the images it loads). root's are where ComfyUI
    itself keeps them, so ComfyUI's own page shows the same ones."""
    w = users.current()
    return FOLDER if not w or w.root else f"comfyshelf/users/{w.user['id']}/workflows"


def forget() -> None:
    """One was saved, renamed or deleted."""
    with _lock:
        _kept.clear()


def title(path: str) -> str:
    """portraits/mine.json: portraits/mine."""
    return path.removeprefix(SAVED).removesuffix(".json")


def read(path: str) -> dict:
    """The workflow file, by its name (saved:<path>). ValueError: not there."""
    from . import context
    rel = path.removeprefix(SAVED)
    wf = None if ".." in rel.replace("\\", "/").split("/") else context.comfy_client.user_file(f"{folder()}/{rel}")
    if not isinstance(wf, dict):
        raise ValueError(f"The workflow {title(path)} no longer exists.")
    return wf


def job(wf: dict, defs) -> dict:
    """The workflow as the job it makes (a file saved in the engine's own form is one already)."""
    return canvas.to_api(wf, defs, random.Random(0)) if isinstance(wf.get("nodes"), list) else wf


def _kind(wf: dict, defs) -> str:
    """What it makes from what, told by its job: a picture that only guides it (a ControlNet's) does not make it one
    that starts from a picture. Worked out once for a workflow, however often the list is read."""
    key = hashlib.sha256(json.dumps(wf, sort_keys=True).encode()).hexdigest()
    with _lock:
        if key in _made:
            _made.move_to_end(key)
            return _made[key]
    kind = converting.kind_of(job(wf, defs))
    with _lock:
        _made[key] = kind
        while len(_made) > 5000:
            _made.popitem(last=False)
    return kind


def every(c, defs) -> list[dict]:
    """The ones New task can open: {path, title, kind, model, family}, by name. Left out: those whose models are of two
    families or of none that is known, and those that need what New task has no place for (converting.usable).
    defs: a node's definition, by its type."""
    from . import context
    where = folder()
    key = (where, c and db._path)
    with _lock:
        was = _kept.get(key)
    if was and time.monotonic() - was[0] < KEEP:
        return was[1]
    book, out = traits.Book(c), []
    try:
        names = context.comfy_client.user_files(where) if context.comfy_client else []
    except comfy.ComfyError:
        names = []  # an engine elsewhere, and not there now: none are offered
    for rel in names:
        if where == FOLDER and rel.startswith("shelf/"):
            continue  # the recipes ComfyShelf wrote there (shelf.py)
        try:
            wf = read(SAVED + rel)
            models = converting.own_models(wf)
            made_for = {book.family(m)[0] for m in models} - {""}
            if len(made_for) == 1 and converting.usable(wf):
                out.append({"path": SAVED + rel, "title": title(rel), "kind": _kind(wf, defs), "model": models[0], "family": made_for.pop()})
        except (ValueError, KeyError, TypeError, AttributeError, IndexError, canvas.CanvasError, comfy.ComfyError):
            continue  # not a workflow, or not one this can read
    with _lock:
        _kept[key] = (time.monotonic(), out)
        while len(_kept) > 50:
            _kept.popitem(last=False)
    return out


def of(c, defs, kind: str, family: str | None) -> list[dict]:
    """The ones that make this kind of thing with this family's models."""
    return [w for w in every(c, defs) if w["kind"] == kind and w["family"] == family]
