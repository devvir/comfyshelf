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


def creatable() -> list:
    """The attributes a job may carry: any people give (each user chooses which New task and the canvas show)."""
    return [a for a in attributes.all() if a.hooks.set]


def clean(want: Any) -> dict:
    """What a job carries, from what was given: attributes given at creation only, each with a value; a list for an
    attribute with many values (commas split), else one value."""
    if not isinstance(want, dict):
        return {}
    out = {}
    for a in creatable():
        v = want.get(a.id)
        if a.many:
            items = v if isinstance(v, list) else str(v or "").split(",")
            vals = [x.strip() if isinstance(x, str) else x for x in items if x not in (None, "") and (not isinstance(x, str) or x.strip())]
            if vals:
                out[a.id] = vals
        elif v not in (None, "") and not (isinstance(v, str) and not v.strip().strip("/")):
            out[a.id] = v.strip().strip("/") if isinstance(v, str) and a.role == "folder" else v.strip() if isinstance(v, str) else v
    return out


def _others(want: dict) -> list:
    return [(a, want[a.id]) for a in creatable() if a.id in want and a.id not in CORE and a.hooks.stored]


def _as_list(v) -> list:
    return v if isinstance(v, list) else [v]


def queued(c: sqlite3.Connection, graph: dict, want: dict | None, profile: int) -> None:
    """A job queued with values (the canvas's output node): its prompt gets those set on the prompt now, when it has
    none yet, so the queue names the job at once."""
    from .. import comfymeta, db, labels
    want = clean(want)
    if not want:
        return
    labels.queued(c, graph, {k: want.get(k) for k in CORE}, profile)
    others = [(a, v) for a, v in _others(want) if a.on_prompt]
    if not others:
        return
    try:
        meta = comfymeta.parse_graph(graph)
    except Exception:  # noqa: BLE001 - not a workflow we understand: its images get them on arrival
        return
    h = meta.get("prompt_hash")
    if not h:
        return
    db.remember_prompt(c, meta, profile)
    for a, v in others:
        if not storage.prompt_values(c, a.id, profile, h):
            storage.put(c, a.id, profile, "prompt", [h], _as_list(v))
    c.commit()


def arrived(c: sqlite3.Connection, sha: str, prompt_hash: str | None, sig: str | None, profile: int = 0, want: dict | None = None) -> None:
    """A new image of a job sent with values (the New task's, by its job; the canvas's, given as want)."""
    from .. import labels
    if want is None:
        row = c.execute("SELECT labels FROM submissions WHERE gen_sig = ? AND labels IS NOT NULL ORDER BY id DESC LIMIT 1", (sig,)).fetchone() if sig else None
        if not row:
            return
        want = json.loads(row[0])
    want = clean(want)
    if not want:
        return
    if any(want.get(k) for k in CORE):
        labels.arrived(c, sha, prompt_hash, sig, profile, {k: want.get(k) for k in CORE})
    for a, v in _others(want):
        vals = _as_list(v)
        if a.on_prompt and prompt_hash and not storage.prompt_values(c, a.id, profile, prompt_hash):
            storage.put(c, a.id, profile, "prompt", [prompt_hash], vals)
            continue
        have = storage.image_values(c, a.id, profile, sha)
        if have is None and a.on_prompt and prompt_hash:
            have = storage.prompt_values(c, a.id, profile, prompt_hash)
        if [str(x).lower() for x in have or []] != [str(x).lower() for x in vals]:
            storage.put(c, a.id, profile, "image", [sha], vals)


def of_image(c: sqlite3.Connection, iid: int, profile: int) -> dict:
    """An image's values of the attributes given at creation (for its workflow's output nodes); a default left out."""
    from ..query import card_cols
    r = c.execute(f"SELECT {card_cols()} FROM images WHERE id = ? AND profile = ?", (iid, profile)).fetchone()
    out = {}
    for a in creatable():
        got = a.hooks.read(a, r) if r is not None and a.hooks.read else None
        v = got and got.get("value")
        if v not in (None, "", []) and v != a.options.get("default"):
            out[a.id] = v
    return out
