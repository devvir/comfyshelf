"""Giving an attribute a value: to prompts, to images (their own), or to queued jobs. The one way in for whatever
gives a value by an attribute's id (the Attributes window, the menus, scripts: routes/attributes.py).

An attribute set on the prompt is given to the jobs' prompts: nothing in the queue overrides a prompt. Any other
attribute is the job's own, and its image's when it arrives (jobvalues.py). What changed is said once it is saved
(image.changed), so the pages show it and files follow a new collection (listeners/filing.py)."""
from __future__ import annotations

import sqlite3
from typing import Any

from .. import events
from . import Attribute, clean_value


def give(c: sqlite3.Connection, a: Attribute, profile: int, *, prompts: list[str] = (), images: list[int] = (), jobs: list[str] = (),
         value: Any = None, inherit: bool = False) -> None:
    """ValueError: the value cannot be, or the attribute is not one given to prompts. jobs: ids the caller may change."""
    from .. import jobqueue, jobvalues
    if prompts and not a.on_prompt:
        raise ValueError(f"{a.label} is given to images, not to prompts.")
    prompts, images, jobs = list(prompts), list(images), list(jobs)
    told = list(prompts)
    if jobs and a.on_prompt:
        a.hooks.set(a, c, {"prompts": [], "images": [], "jobs": jobs}, value, False)
        told += jobqueue.prompts_of(c, jobs)  # their prompts' images have it too
    elif jobs:
        vals = clean_value(a, value)
        for row in c.execute(f"SELECT id, profile FROM queue WHERE id IN ({','.join('?' * len(jobs))})", jobs).fetchall():
            jobvalues.give(c, row["id"], row["profile"], {a.id: (vals if a.many else vals[0]) if vals else None})
    if prompts or images:
        a.hooks.set(a, c, {"prompts": prompts, "images": images, "jobs": []}, value, inherit)
    c.commit()
    if told or images:
        events.emit("image.changed", profile, ids=images, prompts=sorted(set(told)), what=a.id)
