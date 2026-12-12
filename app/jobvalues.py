"""What a job gives its image of its own.

A prompt's collection, tags and the other attributes set on the prompt are never a job's: the prompt is the one place
they live, and a job's are given to its prompt when it is queued (attributes/creation.py: to_prompt). What is left
belongs to the image alone: stars given while it waits or is being generated, an attribute set on images, and tags
saying what was done to an image (enhanced-face), with the rest of its tags.

They are kept as the own values of the job's queued row (placeholders.py): the same table and the same code as any
image's own values. So the gallery shows them while the job waits, every filter works on them, and they are the
image's the moment its file arrives (placeholders.arrived keeps the row and its values). Nothing else stores them."""
from __future__ import annotations

import sqlite3
from typing import Any

from . import attributes, placeholders
from .attributes import storage


def is_own(a, value: Any) -> bool:
    """Whether a value of this attribute can be a job's own: not one set on the prompt, except tags that say what was
    done to the image."""
    from .attributes.creation import done_to
    return not a.on_prompt or (a.id == "tags" and done_to(value))


RATED = "stars"  # given by its own route (routes/queue.py: rate_jobs), not by a set hook like the rest


def _settable() -> dict:
    """The attributes people give, by id."""
    return {a.id: a for a in attributes.all() if a.hooks.set or a.id == RATED}


def _row(c: sqlite3.Connection, pid: str) -> bool:
    """The job's queued row is there (made now for a job queued a moment ago)."""
    sha = placeholders.sha_of(pid)
    if c.execute("SELECT 1 FROM images WHERE sha256 = ?", (sha,)).fetchone():
        return True
    placeholders.sync(c)
    return c.execute("SELECT 1 FROM images WHERE sha256 = ?", (sha,)).fetchone() is not None


def give(c: sqlite3.Connection, pid: str, profile: int, values: dict) -> bool:
    """A job's own values, each in place of what it had of that attribute (None, "" or []: none of its own). Values
    that are a prompt's are left out: they are not a job's to keep. False when the job has no queued row any more
    (it ended, or its image arrived: the image is the one to give them to)."""
    known = _settable()
    mine = {k: v for k, v in (values or {}).items() if k in known and (v in (None, "", []) or is_own(known[k], v))}
    if not mine:
        return True
    if not _row(c, pid):
        return False
    sha = placeholders.sha_of(pid)
    for k, v in mine.items():
        try:
            vals = [] if v in (None, "", []) else attributes.clean_value(known[k], v)
        except ValueError:
            continue
        if vals:
            storage.put(c, k, profile, "image", [sha], vals)
        else:
            storage.drop_own(c, k, profile, [sha])
    return True


def of_many(c: sqlite3.Connection, pids: list[str], profile: int | None = None) -> dict[str, dict]:
    """Jobs' own values by job id ({} for one with none): a list for an attribute with many values, else the value."""
    known, out = _settable(), {pid: {} for pid in pids}
    by_sha = {placeholders.sha_of(pid): pid for pid in pids}
    shas = list(by_sha)
    for i in range(0, len(shas), 500):
        chunk = shas[i:i + 500]
        w = "" if profile is None else f" AND profile = {int(profile)}"
        for attr, target, value in c.execute(f"""SELECT attr, target, value FROM attribute_values WHERE kind = 'image' AND value IS NOT NULL{w}
                                                AND target IN ({','.join('?' * len(chunk))}) ORDER BY rowid""", chunk):
            a = known.get(attr)
            if a is None:
                continue
            got = out[by_sha[target]]
            if a.many:
                got.setdefault(attr, []).append(value)
            else:
                got[attr] = value
    return out


def of(c: sqlite3.Connection, pid: str, profile: int | None = None) -> dict:
    return of_many(c, [pid], profile)[pid]
