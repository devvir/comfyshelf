"""Where attributes people give are kept: one table for all of them (attribute_values), so a new attribute needs
no new column. A value belongs to an image (by its content: sha256, so it survives moves and rescans) or, for an
attribute set on the prompt, to a prompt (by its hash), in a space. An image with values of its own has those;
else its prompt's. An image's own "none" is one row whose value is NULL.

stored() gives an attribute kept here its hooks: its filter, its values with counts, reading and setting it."""
from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable

from . import Hooks, Param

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


def listing(c: sqlite3.Connection, attr: str, on_prompt: bool, profile: int, limit: int | None = None) -> list[dict]:
    """Every value the images of a space have (their own, else their prompt's), with how many have it and when the
    newest was made, the most recent first; values that differ only in case are one. Read from the values' side:
    each value row finds its images by index."""
    theirs = (f"""UNION ALL SELECT i.id, i.made_at, v.value FROM attribute_values v JOIN images i ON i.prompt_hash = v.target AND i.profile = v.profile
                 WHERE v.profile = :p AND v.attr = :a AND v.kind = 'prompt' AND v.value IS NOT NULL AND i.missing = 0 AND NOT {own(attr, "i")}"""
              if on_prompt else "")
    return [dict(r) for r in c.execute(f"""SELECT value AS name, COUNT(DISTINCT id) AS n, MAX(made_at) AS last FROM (
                                             SELECT i.id, i.made_at, v.value FROM attribute_values v JOIN images i ON i.sha256 = v.target AND i.profile = v.profile
                                             WHERE v.profile = :p AND v.attr = :a AND v.kind = 'image' AND v.value IS NOT NULL AND i.missing = 0
                                             {theirs})
                                           GROUP BY lower(value) ORDER BY last DESC LIMIT :n""", {"p": profile, "a": attr, "n": -1 if limit is None else limit})]


def where_any(attr: str, on_prompt: bool, values: list, all_of: bool = False, numeric: bool = False) -> tuple[str, list]:
    """SQL: images with any of these values (case aside; numbers as numbers), or with all of them."""
    if numeric:
        a = [float(x) for x in values]
        have = f"(SELECT COUNT(DISTINCT v.value) {effective(attr, on_prompt)} WHERE v.value IN ({','.join('?' * len(a))}))"
    else:
        a = [str(x).lower() for x in values]
        have = f"(SELECT COUNT(DISTINCT lower(v.value)) {effective(attr, on_prompt)} WHERE lower(v.value) IN ({','.join('?' * len(a))}))"
    return (f"{have} >= ?", a + [len(set(a))]) if all_of else (f"{have} >= 1", a)


def where_path(attr: str, on_prompt: bool, values: list) -> tuple[str, list]:
    """SQL: images whose value is one of these folders, or below one."""
    parts = " OR ".join("(v.value = ? OR v.value LIKE ? || '/%')" for _ in values)
    return f"EXISTS (SELECT 1 {effective(attr, on_prompt)} WHERE {parts})", [x for p in values for x in (p, p)]


def stored(attr_id: str, on_prompt: bool, many: bool, clean: Callable[[object], list] | None = None, all_param: str = "", prefix: bool = False) -> Hooks:
    """Hooks for an attribute kept here. clean(value) -> the values to keep (cleaned, each once); all_param: the
    address value that asks for images with all the picked values ("all") rather than any; prefix: a folder path
    (a filter takes what is below a folder too)."""
    from .columns import listed, searched

    def where(attr, f):
        vals = f.picked.get(attr.key) or []
        if not vals:
            return None
        if prefix:
            return where_path(attr_id, on_prompt, vals)
        return where_any(attr_id, on_prompt, vals, all_of=bool(all_param) and f.extra.get(all_param, "all") != "any")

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
        vals = (clean or (lambda v: [x for x in (v if isinstance(v, list) else [v]) if x not in (None, "")]))(value)
        if to.get("jobs"):
            from .. import queue
            to = {**to, "prompts": sorted({*to.get("prompts", []), *queue.prompts_of(c, to["jobs"])})}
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

    return Hooks(where=where, facet=listed(), values=searched(values), read=read, set=set_, stored=True, axis=lambda a: as_json(attr_id, on_prompt),
                 params=(Param(all_param, "all"),) if all_param else ())


def card_columns(attrs) -> str:
    """For the cards' query: each stored attribute's values (a_<id>, JSON) and whether they are the image's own (o_<id>)."""
    return "".join(f", {as_json(a.id, a.on_prompt)} AS a_{a.id}, {own(a.id) if a.on_prompt else '1'} AS o_{a.id}" for a in attrs)
