"""Giving an attribute a value: to prompts, to images (their own), or to queued jobs. The one way in for whatever
gives a value by an attribute's id (the Attributes window, the menus, scripts: routes/attributes.py).

An attribute set on the prompt is given to the jobs' prompts: nothing in the queue overrides a prompt. Any other
attribute is the job's own, and its image's when it arrives (jobvalues.py). What changed is said once it is saved
(image.changed), so the pages show it and files follow a new collection (listeners/filing.py)."""
from __future__ import annotations

import sqlite3
from typing import Any

from .. import events
from ..states import IMG
from . import Attribute, clean_value


def give(c: sqlite3.Connection, a: Attribute, profile: int, *, prompts: list[str] = (), images: list[int] = (), jobs: list[str] = (),
         value: Any = None, inherit: bool = False) -> None:
    """ValueError: the value cannot be, or the attribute is not one given to prompts. jobs: ids the caller may change."""
    from .. import jobqueue, jobvalues
    if prompts and not a.on_prompt:
        raise ValueError(f"{a.label} is given to images and videos, not to prompts.")
    prompts, images, jobs = list(prompts), list(images), list(jobs)
    if any(i < 0 for i in images):  # waiting jobs, given a value from their cards (waiting.py): as jobs
        from .. import waiting
        cards = waiting.jobs_of(c, images, profile)
        images, jobs = [i for i in images if i > 0], [*jobs, *(j for j in cards.values() if j not in jobs)]
    else:
        cards = {}
    if images and a.on_prompt and not inherit:  # an image not generated yet has nothing of its own over its prompt: the prompt's
        soon = [(r[0], r[1]) for r in c.execute(f"SELECT id, prompt_hash FROM images WHERE missing = {IMG.QUEUED} AND profile = ? AND id IN ({','.join('?' * len(images))})",
                                                [profile, *images])]
        images = [i for i in images if i not in {x for x, _h in soon}]
        prompts = [*prompts, *(h for _x, h in soon if h)]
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
    if told or images or cards:
        events.emit("image.changed", profile, ids=[*images, *cards], prompts=sorted(set(told)), what=a.id)
