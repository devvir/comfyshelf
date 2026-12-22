"""What a job gives its image of its own.

A prompt's collection, tags and the other attributes set on the prompt are never a job's: the prompt is the one place
they live, and a job's are given to its prompt when it is queued (attributes/creation.py: to_prompt). What is left
belongs to the image alone: stars given while it waits or is being generated, how it was enhanced, any attribute
set on images.

They are kept as own values of the job's image-to-be (attribute_values, under placeholders.sha_of(job)): the same
table and the same code as any image's own values. A waiting job has no row in the gallery, and needs none for this.
The row it gets when it starts has that name, so the values are the row's, and they are the image's the moment its
file arrives (placeholders.arrived moves them). A job cancelled while it waits loses them (forget)."""
from __future__ import annotations

import sqlite3
from . import attributes, placeholders
from .attributes import storage


RATED = "stars"  # kept in attribute_values too, by rating.py and hooks of its own (not storage.stored, like the rest)


def _ownable(prompt_less: bool = False) -> dict:
    """The attributes a job can have a value of its own for, by id: an image's (not set on the prompt), kept in
    attribute_values. prompt_less: a job whose workflow has no prompt (Upscale video, say) keeps the prompt's too
    (collection, tags), as a file without a prompt does (creation.arrived): they have no prompt to live on."""
    from .attributes.creation import FOLDER
    return {a.id: a for a in attributes.all()
            if (prompt_less or not a.on_prompt) and (a.hooks.stored or a.id == RATED or (prompt_less and a.role == FOLDER))}


def _there(c: sqlite3.Connection, pid: str) -> bool:
    """The job still has an image to come: it waits or runs, or its file is on its way."""
    from .states import ACTIVE, sql_in
    return (c.execute(f"SELECT 1 FROM queue WHERE id = ? AND state IN {sql_in(ACTIVE)}", (pid,)).fetchone() is not None
            or c.execute("SELECT 1 FROM images WHERE sha256 = ?", (placeholders.sha_of(pid),)).fetchone() is not None)


def forget(c: sqlite3.Connection, pids: list[str]) -> None:
    """Jobs that will make no image (cancelled, or failed): what they were given goes."""
    c.executemany("DELETE FROM attribute_values WHERE kind = 'image' AND target = ?", [(placeholders.sha_of(p),) for p in pids])


def taken(c: sqlite3.Connection, pid: str) -> str | None:
    """What a job was given, as text to keep beside it (a failed job's: failed.py). None: nothing."""
    import json
    rows = [list(r) for r in c.execute("SELECT profile, attr, value, at FROM attribute_values WHERE kind = 'image' AND target = ? ORDER BY rowid", (placeholders.sha_of(pid),))]
    return json.dumps(rows) if rows else None


def given_back(c: sqlite3.Connection, pid: str, kept: str | None) -> None:
    """A job waits again: what it was given when it failed (taken) is its own again."""
    import json
    if kept:
        c.executemany("INSERT INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, 'image', ?, ?, ?)",
                      [(p, a, placeholders.sha_of(pid), v, at) for p, a, v, at in json.loads(kept)])


def give(c: sqlite3.Connection, pid: str, profile: int, values: dict, prompt_less: bool = False) -> bool:
    """A job's own values, each in place of what it had of that attribute (None, "" or []: none of its own). Values
    that are a prompt's are left out: they are not a job's to keep, unless its workflow has no prompt (prompt_less).
    False when the job has no image to come any more (it ended, or its image arrived: the image is the one to give
    them to)."""
    known = _ownable(prompt_less)
    mine = {k: v for k, v in (values or {}).items() if k in known}
    if not mine:
        return True
    if not _there(c, pid):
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
    known, out = _ownable(True), {pid: {} for pid in pids}  # a prompt's attributes are a job's only when it has no prompt
    by_sha = {placeholders.sha_of(pid): pid for pid in pids}
    shas = list(by_sha)
    for i in range(0, len(shas), 500):
        chunk = shas[i:i + 500]
        w = "" if profile is None else f" AND +profile = {int(profile)}"  # (looked up by target: the space has every value)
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
