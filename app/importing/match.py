"""What in the other install's database is the same as something here (notes/design/import.md, section 3). The look
stage counts with it, and the merge uses the same answers, so the two never disagree."""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict

from .. import db

GUEST = "guest"


def users(src: sqlite3.Connection, same: bool = True) -> dict[int, int | None]:
    """Their user ids to ours: root is root, the guest the guest, a name on both sides the same person when `same`
    (question 1), else None (a user who is new here)."""
    here = {r["name"].lower(): r["id"] for r in db.connect().execute("SELECT id, name FROM users")}
    roles = {r["role"]: r["id"] for r in db.connect().execute("SELECT id, role FROM users WHERE role IN ('root', 'guest')")}
    out = {}
    for r in src.execute("SELECT id, name, role FROM users"):
        if r["role"] in ("root", GUEST):
            out[r["id"]] = roles.get(r["role"])
        else:
            out[r["id"]] = here.get(r["name"].lower()) if same else None
    return out


def spaces(src: sqlite3.Connection, same: bool = True) -> dict[int, int | None]:
    """Their space ids to ours: a user's own space is the same person's here, a shared space one of the same name;
    None: a space that is new here."""
    c = db.connect()
    u = users(src, same)
    own = {r["owner"]: r["id"] for r in c.execute("SELECT id, owner FROM profiles WHERE owner IS NOT NULL")}
    shared = {r["name"].lower(): r["id"] for r in c.execute("SELECT id, name FROM profiles WHERE owner IS NULL")}
    out = {}
    for r in src.execute("SELECT id, name, owner FROM profiles"):
        if r["owner"] is not None:
            mine = u.get(r["owner"])
            out[r["id"]] = own.get(mine) if mine is not None else None
        else:
            out[r["id"]] = shared.get(r["name"].lower())
    return out


def many(attr: str, src: sqlite3.Connection) -> bool:
    """Whether an attribute holds several values (tags): combined on import, never a question."""
    from .. import attributes
    a = attributes.get(attr)
    if a is not None:
        return a.many
    r = src.execute("SELECT def FROM attribute_defs WHERE id = ?", (attr,)).fetchone()
    return bool(r) and json.loads(r["def"]).get("type") == "labels"


def _values(c: sqlite3.Connection, profiles: dict[int, int | None] | None = None) -> dict[tuple, set]:
    out: dict[tuple, set] = defaultdict(set)
    for r in c.execute("SELECT profile, attr, kind, target, value FROM attribute_values"):
        p = r["profile"] if profiles is None else profiles.get(r["profile"])
        if p is not None:
            out[(p, r["attr"], r["kind"], r["target"])].add(r["value"])
    return out


def differing_values(src: sqlite3.Connection, same: bool = True) -> list[tuple]:
    """One-value attributes (stars, collection, your own) set on both sides to different values, in a space both
    sides share (question 2): (our space, attribute, image or prompt, its sha256 or hash)."""
    theirs = _values(src, spaces(src, same))
    ours = _values(db.connect())
    out = []
    for k, v in theirs.items():
        o = ours.get(k)
        if o and o != v and not many(k[1], src):
            out.append(k)
    return out


def differing_names(src: sqlite3.Connection, same: bool = True) -> list[tuple]:
    """Short names and notes given on both sides with different texts (question 2): (table, kind, name, our user)."""
    u = users(src, same)
    c = db.connect()
    out = []
    for table, col in (("aliases", "alias"), ("notes", "note")):
        ours = {(r["kind"], r["name"], r["user"]): r[col] for r in c.execute(f"SELECT kind, name, user, {col} FROM {table}")}  # noqa: S608 - fixed names
        for r in src.execute(f"SELECT kind, name, user, {col} FROM {table}"):  # noqa: S608
            mine = 0 if r["user"] == 0 else u.get(r["user"])
            if mine is None:
                continue
            o = ours.get((r["kind"], r["name"], mine))
            if o is not None and o != r[col]:
                out.append((table, r["kind"], r["name"], mine))
    return out


def differing_attributes(src: sqlite3.Connection) -> list[str]:
    """Attributes defined on both sides with the same id, and another type or other choices (question 3)."""
    here = {r["id"]: json.loads(r["def"]) for r in db.connect().execute("SELECT id, def FROM attribute_defs")}
    out = []
    for r in src.execute("SELECT id, def FROM attribute_defs"):
        d, mine = json.loads(r["def"]), here.get(r["id"])
        if mine is not None and (mine.get("type"), mine.get("options")) != (d.get("type"), d.get("options")):
            out.append(r["id"])
    return out
