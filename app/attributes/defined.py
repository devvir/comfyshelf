"""Attributes root defines in Settings (Image attributes), on the built-in types, kept in the database and loaded
as one more module (custom); modules switched on or off (those not required); and where each user shows each
attribute (Show), over its definition's defaults."""
from __future__ import annotations

import json
import re
import sqlite3
import time

from . import Attribute, DefinitionError, Module, Show

TABLE = """CREATE TABLE IF NOT EXISTS attribute_defs (   -- attributes root defined (Settings > Image attributes)
  id   TEXT PRIMARY KEY,
  def  TEXT NOT NULL,            -- {label, type, on_prompt, options}
  at   REAL
);
CREATE TABLE IF NOT EXISTS attribute_modules (   -- modules switched off (a module not listed is on)
  id      TEXT PRIMARY KEY,
  enabled INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS attribute_show (   -- where a user shows an attribute, over its definition's defaults
  user INTEGER NOT NULL,
  attr TEXT NOT NULL,
  show TEXT NOT NULL,            -- {sidebar, menu, panel, card, create, axis}
  PRIMARY KEY (user, attr)
);
"""
CUSTOM = "custom"
TYPES = ("text", "path", "labels", "choice", "number", "rating", "flag")  # what root may define attributes as
SLUG = re.compile(r"[^a-z0-9]+")


def _hooks(a: Attribute):
    from . import storage
    return storage.stored(a.id, a.on_prompt, a.many, clean=cleaner(a), all_param=f"{a.key}_mode" if a.many else "", prefix=a.type == "path")


def cleaner(a: Attribute):
    """What a value given to the attribute becomes: the values to keep (a 400 for one that cannot be)."""
    from fastapi import HTTPException

    def run(v) -> list:
        items = v if isinstance(v, list) else [] if v in (None, "") else [v]
        out, seen = [], set()
        for x in items:
            if a.type in ("number", "rating"):
                try:
                    x = float(x)
                except (TypeError, ValueError):
                    raise HTTPException(400, f"{a.label}: a number") from None
                x = int(x) if x == int(x) else x
                lo, hi = a.options.get("min"), a.options.get("max")
                if (lo is not None and x < lo) or (hi is not None and x > hi):
                    raise HTTPException(400, f"{a.label}: from {lo} to {hi}")
            elif a.type == "flag":
                x = 1 if x in (True, 1, "1", "yes", "true") else 0
            else:
                x = str(x).strip()[:120]
                if a.type == "path":
                    x = "/".join(p.strip() for p in x.replace("\\", "/").split("/") if p.strip())
                if a.type == "choice" and x not in (a.options.get("choices") or {}):
                    raise HTTPException(400, f"{a.label}: one of {', '.join(a.options.get('choices') or {})}")
                if not x:
                    continue
            if str(x).lower() not in seen:
                seen.add(str(x).lower())
                out.append(x)
        return out if a.many else out[:1]
    return run


def _attribute(id: str, d: dict) -> Attribute:
    a = Attribute(id, d["label"], d["type"], "user", many=d["type"] == "labels", on_prompt=bool(d.get("on_prompt")), options=d.get("options") or {},
                  show=Show(**{"sidebar": 1000, "menu": 1000, "panel": True, "axis": True, **(d.get("show") or {})}))
    return Attribute(**{**a.__dict__, "hooks": _hooks(a)})


def module(c: sqlite3.Connection) -> Module:
    rows = c.execute("SELECT id, def FROM attribute_defs ORDER BY at, id").fetchall()
    return Module(CUSTOM, "Your attributes", tuple(_attribute(r[0], json.loads(r[1])) for r in rows))


def disabled(c: sqlite3.Connection) -> set[str]:
    return {r[0] for r in c.execute("SELECT id FROM attribute_modules WHERE enabled = 0")}


def define(c: sqlite3.Connection, label: str, type: str, on_prompt: bool = False, options: dict | None = None) -> str:
    """A new attribute (its id from its name); a DefinitionError says what is wrong with it."""
    from . import all as every, all_types, _check
    label = label.strip()[:40]
    if not label:
        raise DefinitionError("a name")
    if type not in TYPES:
        raise DefinitionError(f"a type, one of {', '.join(TYPES)}")
    base = SLUG.sub("_", label.lower()).strip("_") or "attribute"
    taken = {a.id for a in every()} | {a.key for a in every()} | {r[0] for r in c.execute("SELECT id FROM attribute_defs")}
    id, n = base, 2
    while id in taken:
        id, n = f"{base}_{n}", n + 1
    options = {k: v for k, v in (options or {}).items() if k in ("choices", "min", "max")}
    if type == "choice":
        names = [str(x).strip() for x in (options.get("choices") or []) if str(x).strip()]
        if not names:
            raise DefinitionError("some choices")
        options["choices"] = {x: x for x in names}
    if type == "rating":
        options = {"min": int(options.get("min") or 1), "max": int(options.get("max") or 5)}
    if any(a.label.lower() == label.lower() for a in every()):
        raise DefinitionError(f"{label}: an attribute has that name already")
    _check(Attribute(id, label, type, "user", module=CUSTOM, options=options), all_types())
    c.execute("INSERT INTO attribute_defs (id, def, at) VALUES (?, ?, ?)", (id, json.dumps({"label": label, "type": type, "on_prompt": on_prompt, "options": options}), time.time()))
    c.commit()
    return id


def forget(c: sqlite3.Connection, id: str) -> None:
    """An attribute root defined, gone, with every value given to it (in every space) and where each user showed it."""
    c.execute("DELETE FROM attribute_defs WHERE id = ?", (id,))
    c.execute("DELETE FROM attribute_values WHERE attr = ?", (id,))
    c.execute("DELETE FROM attribute_show WHERE attr = ?", (id,))
    c.commit()


def shown(c: sqlite3.Connection, user: int) -> dict[str, dict]:
    """Where this user shows each attribute (only those they changed)."""
    return {r[0]: json.loads(r[1]) for r in c.execute("SELECT attr, show FROM attribute_show WHERE user = ?", (user,))}


def show(c: sqlite3.Connection, user: int, attr: str, values: dict) -> None:
    keep = {k: v for k, v in values.items() if k in Show.__dataclass_fields__}
    c.execute("INSERT INTO attribute_show (user, attr, show) VALUES (?, ?, ?) ON CONFLICT (user, attr) DO UPDATE SET show = excluded.show",
              (user, attr, json.dumps(keep)))
    c.commit()
