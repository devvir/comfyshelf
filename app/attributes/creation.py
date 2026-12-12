"""Attributes given when an image is made (those marked show.create: New task, the canvas's output node): what a
job carries, and what its images get as they arrive. A prompt that has no value of an attribute set on the prompt
gets the job's (every image of it has it then); otherwise each image keeps the job's as its own, where it differs.

Collection and tags go through labels.py (the collection also decides the folder); any other attribute kept in
attribute_values (storage.py) the same way here."""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from .. import attributes
from . import storage

CORE = ("collection", "tags")  # labels.py's


DONE_TO = "enhanced-"  # tags saying what was done to an image (enhance.tag_of): its own, not carried on


def creatable() -> list:
    """The attributes New task and the canvas offer, and a new job takes from its source: those people give to a
    prompt (each user chooses which are shown). What belongs to one image (a rating of it, say) is given once the
    image is there to look at, or to a job already queued (carried)."""
    return [a for a in attributes.all() if a.hooks.set and a.on_prompt]


def carried() -> list:
    """The attributes a job may carry to its images: any that people give. A queued job can be given a value in the
    Attributes window, an image being generated can be given stars, and an enhanced image takes its source's."""
    return [a for a in attributes.all() if a.hooks.set]


def clean(want: Any) -> dict:
    """What a job carries, from what was given: values of attributes people give, each cleaned as its attribute
    says (a value that cannot be is left out); a list for an attribute with many values, else one value."""
    if not isinstance(want, dict):
        return {}
    out = {}
    for a in carried():
        if a.id not in want or a.hooks.clean is None:
            continue
        v = want[a.id]
        try:
            vals = a.hooks.clean(v.split(",") if a.many and isinstance(v, str) else v)
        except Exception:  # noqa: BLE001 - a value that cannot be (ValueError, or a module's HTTPException): not carried
            continue
        if vals:
            out[a.id] = vals if a.many else vals[0]
    return out


def _others(want: dict) -> list:
    return [(a, want[a.id]) for a in carried() if a.id in want and a.id not in CORE and a.hooks.stored]


def _as_list(v) -> list:
    return v if isinstance(v, list) else [v]


def queued(c: sqlite3.Connection, pid: str, graph: dict, want: dict | None, profile: int) -> None:
    """A job queued with values (the canvas's output node): those set on the prompt are its prompt's now, so the
    queue, the gallery and the images all show them at once; the rest are the job's own (jobvalues.py)."""
    from .. import jobvalues
    want = clean(want)
    if want:
        jobvalues.give(c, pid, profile, to_prompt(c, graph, want, profile))
        c.commit()


def arrived(c: sqlite3.Connection, sha: str, prompt_hash: str | None, profile: int, said: dict | None) -> None:
    """A new file no job of this space made (one of ours becomes its queued row, with its values: placeholders.py),
    with what the file says it was made to have (labels.sent_with). Its prompt's where the prompt has none; its own
    what belongs to an image alone."""
    from .. import labels
    want = clean(said)
    if not want:
        return
    if any(want.get(k) for k in CORE):
        labels.arrived(c, sha, prompt_hash, profile, {k: want.get(k) for k in CORE})
    for a, v in _others(want):
        vals = _as_list(v)
        if a.on_prompt and prompt_hash:
            if not storage.prompt_values(c, a.id, profile, prompt_hash):
                storage.put(c, a.id, profile, "prompt", [prompt_hash], vals)
            continue  # the prompt's: what the file says does not override it
        storage.put(c, a.id, profile, "image", [sha], vals)


def in_file(c: sqlite3.Connection, row) -> dict[str, dict]:
    """What a job's files say they were made to have, by the output node that saves each (as its file names say,
    jobqueue.mark): the job's values as they are when it is handed to the engine. A file taken elsewhere (another
    ComfyShelf, or this one after its job is forgotten) is filed by them. {} when the job has none."""
    from .. import jobqueue
    try:
        graph = json.loads(row["graph"])
    except (ValueError, TypeError):
        return {}
    has = of_job(c, row["id"], row["profile"])
    if not has:
        return {}
    return {jobqueue.mark(k): has for k, n in graph.items() if isinstance(n, dict) and "filename_prefix" in (n.get("inputs") or {})}


def of_image(c: sqlite3.Connection, iid: int, profile: int) -> dict:
    """An image's values of the attributes given at creation (for its workflow's output nodes); a default left out."""
    from ..query import card_cols
    r = c.execute(f"SELECT {card_cols()} FROM images WHERE id = ? AND profile = ?", (iid, profile)).fetchone()
    out = {}
    for a in carried():
        got = a.hooks.read(a, r) if r is not None and a.hooks.read else None
        v = got and got.get("value")
        if v not in (None, "", []) and v != a.options.get("default"):
            out[a.id] = v
    return out


def of_job(c: sqlite3.Connection, prompt_id: str, profile: int) -> dict:
    """A queued job's values of the attributes given at creation: its prompt's, and what the job gives its image of
    its own (jobvalues.py); a default left out."""
    from .. import comfymeta, jobqueue, jobvalues
    row = c.execute("SELECT * FROM queue WHERE id = ? AND profile = ?", (prompt_id, profile)).fetchone()
    if row is None:
        return {}
    try:
        h = comfymeta.parse_graph(jobqueue.graph_of(c, prompt_id) or {}).get("prompt_hash")
    except Exception:  # noqa: BLE001 - not a workflow we understand: only what the job gives
        h = None
    out = {}
    for a in carried():
        vals = storage.prompt_values(c, a.id, profile, h) if h and a.on_prompt else []  # the collection too (labels.py keeps it there)
        v = vals if a.many else (vals[0] if vals else None)
        if v not in (None, "", []) and v != a.options.get("default"):
            out[a.id] = v
    return clean({**out, **jobvalues.of(c, prompt_id, profile)})


def inherited(c: sqlite3.Connection, row: dict, profile: int) -> dict:
    """What a new job made from a template row takes from it: a queued job's values (its prompt's), or an image's,
    as its new images will have them: its prompt's where the prompt has one (they share it), else the image's own."""
    keys = row.keys()
    got = {}
    if "id" in keys and row["id"] is not None:
        got = clean(of_image(c, row["id"], profile))
        h = row["prompt_hash"] if "prompt_hash" in keys else None
        for a in creatable():
            vals = storage.prompt_values(c, a.id, profile, h) if h else []
            if vals:
                got[a.id] = vals if a.many else vals[0]
    elif "prompt_id" in keys and row["prompt_id"]:
        got = of_job(c, row["prompt_id"], profile)
    offered = {a.id for a in creatable()}
    got = {k: v for k, v in got.items() if k in offered}  # what belongs to the source image alone (a rating of it) stays with it
    if isinstance(got.get("tags"), list):  # what was done to the source (enhanced-face...) is not true of what is generated from it
        got["tags"] = [t for t in got["tags"] if not str(t).startswith(DONE_TO)]
        if not got["tags"]:
            del got["tags"]
    return got


def done_to(tags) -> bool:
    """Tags saying what was done to an image (enhanced-face...): they belong to that image alone."""
    return isinstance(tags, list) and any(str(t).startswith(DONE_TO) for t in tags)


def to_prompt(c: sqlite3.Connection, graph: dict, want: dict, profile: int, fill: bool = False, cleared: tuple = ()) -> dict:
    """A job's values of the attributes set on the prompt, given to its prompt now (recorded if new): the prompt is
    the one place they live, so the job, the queue and the images all show them at once. fill: only where the prompt
    has none (what a new job takes from its source); else they replace the prompt's (what was chosen for it).
    cleared: the prompt's own taken away. What stays with the job (returned): what belongs to its images alone
    (stars; tags saying what was done to them, with the rest of their tags), and everything when the workflow has
    no prompt we can name."""
    from .. import comfymeta, db, labels
    try:
        meta = comfymeta.parse_graph(graph)
    except Exception:  # noqa: BLE001 - not a workflow we understand: its images get them as their own
        return want
    h = meta.get("prompt_hash")
    if not h:
        return want
    db.remember_prompt(c, meta, profile)
    on_prompt = {a.id: a for a in carried() if a.on_prompt}
    keep, core = {}, {}
    for k, v in want.items():
        if k not in on_prompt:
            keep[k] = v
            continue
        if k == "tags" and done_to(v):
            keep[k] = v  # the image's own, whole; the prompt gets the rest of them
            v = [t for t in v if not str(t).startswith(DONE_TO)]
        has = labels.prompt_collection(c, profile, h) if k == "collection" else storage.prompt_values(c, k, profile, h)
        if fill and has:
            continue
        if k in CORE:
            core[k] = v
        elif v not in (None, "", []):
            storage.put(c, k, profile, "prompt", [h], _as_list(v))
    for k in cleared:
        if k in on_prompt and k not in want:
            if k in CORE:
                core[k] = None if k == "collection" else []
            else:
                storage.put(c, k, profile, "prompt", [h], [])
    if core:
        labels.apply_prompts(c, profile, [h], core.get("collection", ...), core.get("tags", ...))
    return keep


def computed(c: sqlite3.Connection, sha: str, prompt_hash: str | None, profile: int, image: dict) -> None:
    """A new image's values that modules work out (their compute hook: from its prompt, its size...), for each
    attribute it has no value of yet (its own, or its prompt's). A module's mistake leaves its value out."""
    import logging
    for a in attributes.all():
        if not (a.hooks.compute and a.hooks.stored):
            continue
        if storage.image_values(c, a.id, profile, sha) is not None or (a.on_prompt and prompt_hash and storage.prompt_values(c, a.id, profile, prompt_hash)):
            continue
        try:
            vals = a.hooks.clean(a.hooks.compute(a, image)) if a.hooks.clean else []
        except Exception:  # noqa: BLE001 - a module's mistake: logged, the image comes in without it
            logging.getLogger("comfyshelf.attributes").exception("%s: no value worked out", a.id)
            continue
        if vals:
            storage.put(c, a.id, profile, "image", [sha], vals)
