"""Where attributes people give are kept: one table for all of them (attribute_values), so a new attribute needs
no new column. A value belongs to an image (by its content: sha256, so it survives moves and rescans) or, for an
attribute set on the prompt, to a prompt (by its hash), in a space. An image with values of its own has those;
else its prompt's. An image's own "none" is one row whose value is NULL.

stored() gives an attribute kept here its hooks: its filter, its values with counts, reading and setting it."""
from __future__ import annotations

import contextvars
import sqlite3
import time
from collections.abc import Callable

from . import Hooks, Param
from ..states import IMG

TABLE = """CREATE TABLE IF NOT EXISTS attribute_values (   -- values of attributes people give (app/attributes/storage.py)
  profile INTEGER NOT NULL,      -- the space
  attr    TEXT NOT NULL,         -- the attribute's id
  kind    TEXT NOT NULL,         -- image | prompt
  target  TEXT NOT NULL,         -- the image's sha256, or the prompt's hash
  value,                         -- as given (numbers stay numbers); NULL: an image's own "none"
  at      REAL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_attribute_values ON attribute_values(profile, attr, kind, target, value);
CREATE INDEX IF NOT EXISTS ix_attribute_values ON attribute_values(profile, attr, value);
CREATE INDEX IF NOT EXISTS ix_attribute_values_target ON attribute_values(target);   -- everything one image or job has (jobvalues.py)
"""


def own(attr: str, img: str = "images") -> str:
    """SQL: the image has values of its own for the attribute."""
    return (f"EXISTS (SELECT 1 FROM attribute_values o WHERE o.profile = {img}.profile AND o.attr = '{attr}' AND o.kind = 'image'"
            f" AND o.target = {img}.sha256)")


def effective(attr: str, on_prompt: bool, img: str = "images") -> str:
    """SQL, a FROM clause: the rows (v: value, rowid) of the attribute's values an image has: its own, else its
    prompt's. Each part is one lookup on the unique index (profile, attr, kind, target): no scan, whatever the size."""
    mine = f"SELECT o.value, o.rowid AS r FROM attribute_values o WHERE o.profile = {img}.profile AND o.attr = '{attr}' AND o.kind = 'image' AND o.target = {img}.sha256"
    if not on_prompt:
        return f"FROM ({mine}) v"
    theirs = (f"SELECT p.value, p.rowid FROM attribute_values p WHERE p.profile = {img}.profile AND p.attr = '{attr}' AND p.kind = 'prompt'"
              f" AND p.target = {img}.prompt_hash AND NOT {own(attr, img)}")
    return f"FROM ({mine} UNION ALL {theirs}) v"


def as_json(attr: str, on_prompt: bool, img: str = "images") -> str:
    """SQL: an image's values as a JSON list, in the order given (its "none" left out)."""
    return f"(SELECT coalesce(json_group_array(value), '[]') FROM (SELECT v.value {effective(attr, on_prompt, img)} WHERE v.value IS NOT NULL ORDER BY v.r))"


def first(attr: str, on_prompt: bool, img: str = "images") -> str:
    """SQL: an image's value (one value)."""
    return f"(SELECT v.value {effective(attr, on_prompt, img)} WHERE v.value IS NOT NULL LIMIT 1)"


def prompt_values(c: sqlite3.Connection, attr: str, profile: int, h: str) -> list:
    return [r[0] for r in c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'prompt' AND target = ? AND value IS NOT NULL ORDER BY rowid",
                                    (profile, attr, h))]


def image_values(c: sqlite3.Connection, attr: str, profile: int, sha: str) -> list | None:
    """An image's own values (None: it has none of its own, its prompt's count)."""
    rows = c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'image' AND target = ? ORDER BY rowid", (profile, attr, sha)).fetchall()
    return [r[0] for r in rows if r[0] is not None] if rows else None


def put(c: sqlite3.Connection, attr: str, profile: int, kind: str, targets: list[str], values: list) -> None:
    """These targets' values, in place of what they had (an image given none: its own "none")."""
    now = time.time()
    for t in targets:
        c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = ? AND kind = ? AND target = ?", (profile, attr, kind, t))
        rows = values or ([None] if kind == "image" else [])
        c.executemany("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, ?, ?, ?, ?)",
                      [(profile, attr, kind, t, v, now) for v in rows])


def drop_own(c: sqlite3.Connection, attr: str, profile: int, shas: list[str]) -> None:
    """These images' own values gone: their prompt's again."""
    c.executemany("DELETE FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'image' AND target = ?", [(profile, attr, s) for s in shas])


FRESH = 3600  # seconds a value given to a prompt is listed with no image and no job yet known to make one (a job just queued, not yet read)


def listing(c: sqlite3.Connection, attr: str, on_prompt: bool, profile: int, limit: int | None = None) -> list[dict]:
    """Every value the images of a space have (their own, else their prompt's), with how many have it (n) and when the
    newest was made, the most recent first; values that differ only in case are one. A value given to a prompt that
    has no image yet but jobs waiting or running in the queue is there too, with none, so it can be picked at once
    (a value given in the last hour too: its jobs may not be read yet). A value whose images are all gone, and no
    job will make one, is not listed: lists never fill up with collections and tags nothing has. Read from the
    values' side: each value row finds its images by index."""
    theirs = (f"""UNION ALL SELECT i.id, i.made_at, v.value FROM attribute_values v JOIN images i ON i.prompt_hash = v.target AND i.profile = v.profile
                 WHERE v.profile = :p AND v.attr = :a AND v.kind = 'prompt' AND v.value IS NOT NULL AND i.missing = {IMG.PRESENT} AND NOT {own(attr, "i")}
                 UNION ALL SELECT NULL, v.at, v.value FROM attribute_values v
                 WHERE v.profile = :p AND v.attr = :a AND v.kind = 'prompt' AND v.value IS NOT NULL
                 AND NOT EXISTS (SELECT 1 FROM images i WHERE i.prompt_hash = v.target AND i.profile = v.profile AND i.missing = {IMG.PRESENT})
                 AND (v.at > :fresh OR EXISTS (SELECT 1 FROM job_info j JOIN queue q ON q.id = j.id
                      WHERE j.d_hash = v.target AND q.profile = v.profile AND q.state IN ('waiting', 'running')))"""
              if on_prompt else "")
    from .. import counts
    work = lambda: [dict(r) for r in c.execute(f"""SELECT value AS name, COUNT(DISTINCT id) AS n, MAX(made_at) AS last FROM (
                                             SELECT i.id, i.made_at, v.value FROM attribute_values v JOIN images i ON i.sha256 = v.target AND i.profile = v.profile
                                             WHERE v.profile = :p AND v.attr = :a AND v.kind = 'image' AND v.value IS NOT NULL AND i.missing = {IMG.PRESENT}
                                             {theirs})
                                           GROUP BY lower(value) ORDER BY last DESC LIMIT :n""",
                                           {"p": profile, "a": attr, "n": -1 if limit is None else limit, "fresh": time.time() - FRESH})]
    # a library of 100,000 images takes most of a second to count: kept until an image or a value changes
    return [dict(r) for r in counts.kept(c, attr, ("listing", on_prompt, profile, limit), work)]


# the table a filter is written over: the images, or the waiting jobs read as images (waiting.py: reading)
SOURCE: contextvars.ContextVar[str] = contextvars.ContextVar("filter_source", default="images")


def _having(attr: str, on_prompt: bool, cond: str, args: list) -> tuple[str, list]:
    """SQL: the images that have a value meeting cond (over v.value), their own or else their prompt's. Read from the
    values' side: the rows that meet it find their images by index, so the cost follows how many images match, not
    how many there are (asked image by image, a library of 100,000 took a second per filter). CROSS JOIN: SQLite
    keeps that order, values first."""
    from .. import users
    P = int(users.profile_id())
    mine = (f"SELECT i.id FROM attribute_values v CROSS JOIN {SOURCE.get()} i ON i.sha256 = v.target AND i.profile = v.profile"
            f" WHERE v.profile = {P} AND v.attr = '{attr}' AND v.kind = 'image' AND ({cond})")
    if not on_prompt:
        return f"images.id IN ({mine})", list(args)
    theirs = (f"SELECT i.id FROM attribute_values v CROSS JOIN {SOURCE.get()} i ON i.prompt_hash = v.target AND i.profile = v.profile"
              f" WHERE v.profile = {P} AND v.attr = '{attr}' AND v.kind = 'prompt' AND ({cond}) AND NOT {own(attr, 'i')}")
    return f"images.id IN ({mine} UNION {theirs})", [*args, *args]


def where_any(attr: str, on_prompt: bool, values: list, all_of: bool = False, numeric: bool = False) -> tuple[str, list]:
    """SQL: images with any of these values (case aside; numbers as numbers), or with all of them."""
    a = list(dict.fromkeys(float(x) for x in values)) if numeric else list(dict.fromkeys(str(x).lower() for x in values))
    col = "v.value" if numeric else "lower(v.value)"
    if not all_of:
        return _having(attr, on_prompt, f"{col} IN ({','.join('?' * len(a))})", a)
    parts = [_having(attr, on_prompt, f"{col} = ?", [x]) for x in a]  # each value in turn: an image in every one of them
    return " AND ".join(f"({sql})" for sql, _ in parts), [x for _, args in parts for x in args]


def where_path(attr: str, on_prompt: bool, values: list) -> tuple[str, list]:
    """SQL: images whose value is one of these folders, or below one."""
    parts = " OR ".join("(v.value = ? OR v.value LIKE ? || '/%')" for _ in values)
    return _having(attr, on_prompt, parts, [x for p in values for x in (p, p)])


def where_ranges(attr: str, on_prompt: bool, spans: list[tuple[float, float]]) -> tuple[str, list]:
    """SQL: images with a value in one of these ranges (from, to, both included)."""
    parts = " OR ".join("v.value BETWEEN ? AND ?" for _ in spans)
    return _having(attr, on_prompt, parts, [x for r in spans for x in r])


def stored(a, clean: Callable[[object], list] | None = None, all_param: str | None = None) -> Hooks:
    """Hooks for an attribute kept here, its behaviour its type's: how a given value is cleaned (or clean(value) ->
    the values to keep), how a filter matches (exact, numbers, a folder and below). With many values, all_param is the
    address value that says whether images need any of the picked values (the default) or all of them ({key}_mode unless given); a number
    also takes ranges ({key}_ranges)."""
    from fastapi import HTTPException

    from . import all_types, clean_value
    from .columns import listed, none_or_any, parse_ranges, searched, with_none
    attr_id, on_prompt, many = a.id, a.on_prompt, a.many
    t = all_types().get(a.type)
    match = t.match if t else "exact"
    mode = (all_param or f"{a.key}_mode") if many else ""
    ranges = f"{a.key}_ranges" if match == "number" and t and t.ranged else ""
    keep = clean or (lambda v: clean_value(a, v))

    def where(attr, f):
        vals, spans = f.picked.get(attr.key) or [], parse_ranges(f.extra.get(ranges, "")) if ranges else []
        if not vals and not spans:
            return None
        every = bool(mode) and f.extra.get(mode, "any") == "all"
        vals, parts, args = none_or_any(vals, *has(attr))
        if vals:
            try:
                w, x = where_path(attr_id, on_prompt, vals) if match == "prefix" else where_any(attr_id, on_prompt, vals, all_of=every, numeric=match == "number")
            except ValueError:
                raise HTTPException(400, f"{attr.label} must be a number.") from None
            parts.append(w); args += x
        if spans:
            w, x = where_ranges(attr_id, on_prompt, spans)
            parts.append(w); args += x
        return "(" + (" AND " if every else " OR ").join(f"({p})" for p in parts) + ")", args

    def has(_attr) -> tuple[str, list]:
        # asked image by image, two lookups each: most images are on one side or the other, and a page needs only the first
        return f"EXISTS (SELECT 1 {effective(attr_id, on_prompt)} WHERE v.value IS NOT NULL)", []

    def values(attr, c, extra):
        from .. import users
        return [{"value": r["name"], "count": r["n"], "label": None} for r in listing(c, attr_id, on_prompt, users.profile_id())]

    def read(attr, r):
        key = f"a_{attr_id}"
        if key not in r.keys():
            return None
        import json
        got = json.loads(r[key] or "[]")
        return {"value": got if many else (got[0] if got else None), "own": bool(r[f"o_{attr_id}"])}

    def set_(attr, c, to: dict, value, inherit: bool):
        from .. import users
        P = users.profile_id()
        try:
            vals = keep(value)
        except ValueError as e:
            raise HTTPException(400, str(e)) from None
        if to.get("jobs"):
            from .. import jobqueue
            to = {**to, "prompts": sorted({*to.get("prompts", []), *jobqueue.prompts_of(c, to["jobs"])})}
        if to.get("prompts"):
            from .. import db
            db.know_prompts(c, P, to["prompts"])
            put(c, attr_id, P, "prompt", to["prompts"], vals)
        if to.get("images"):
            shas = [r[0] for r in c.execute(f"SELECT sha256 FROM images WHERE profile = ? AND id IN ({','.join('?' * len(to['images']))})", [P, *to["images"]])]
            if inherit:
                drop_own(c, attr_id, P, shas)
            else:
                put(c, attr_id, P, "image", shas, vals)
        c.commit()

    params = (Param(mode, "any", mode=True),) if mode else ()  # several picked: images with any of them (the default), or all of them
    params += (Param(ranges, check=parse_ranges, narrows=True),) if ranges else ()
    from . import sorting
    return Hooks(where=where, facet=with_none(listed(), has), values=searched(values), read=read, set=set_, stored=True, clean=keep,
                 axis=lambda _a: as_json(attr_id, on_prompt), params=params,
                 key=sorting.edge(effective(attr_id, on_prompt) + " WHERE v.value IS NOT NULL", "v.value", match == "number"))


def card_columns(attrs) -> str:
    """For the cards' query: each stored attribute's values (a_<id>, JSON) and whether they are the image's own (o_<id>)."""
    return "".join(f", {as_json(a.id, a.on_prompt)} AS a_{a.id}, {own(a.id) if a.on_prompt else '1'} AS o_{a.id}" for a in attrs)
