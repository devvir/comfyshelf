"""Attributes root defines in Settings (Attributes), on the built-in types, kept in the database and loaded
as one more module (custom); modules switched on or off (those not required), and single attributes switched off; and where each user shows each
attribute (Show), over its definition's defaults."""
from __future__ import annotations

import json
import re
import sqlite3
import time

from . import Attribute, DefinitionError, Module, Show

TABLE = """CREATE TABLE IF NOT EXISTS attribute_defs (   -- attributes root defined (Settings > Attributes)
  id   TEXT PRIMARY KEY,
  def  TEXT NOT NULL,            -- {label, type, on_prompt, options}
  at   REAL
);
CREATE TABLE IF NOT EXISTS attribute_modules (   -- modules switched off (a module not listed is on)
  id      TEXT PRIMARY KEY,
  enabled INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS attribute_off (   -- single attributes root switched off for everyone (their module stays on)
  id TEXT PRIMARY KEY,
  at REAL
);
CREATE TABLE IF NOT EXISTS attribute_show (   -- where a user shows an attribute, over its definition's defaults
  user INTEGER NOT NULL,
  attr TEXT NOT NULL,
  show TEXT NOT NULL,            -- {sidebar, menu, card, create, axis: on or off there; order: its place in every list}
  PRIMARY KEY (user, attr)
);
"""
CUSTOM = "custom"
SLUG = re.compile(r"[^a-z0-9]+")


def definable() -> list[str]:
    """The types root may define attributes of: the app's and installed modules' that say so."""
    from . import all_types
    return [t.id for t in all_types().values() if t.definable]


def _attribute(id: str, d: dict) -> Attribute:
    from . import storage
    a = Attribute(id, d["label"], d["type"], "user", many=d["type"] == "labels", on_prompt=bool(d.get("on_prompt")), options=d.get("options") or {},
                  show=Show(**{"sidebar": 1000, "panel": True, "axis": True, "sort": 1000, "sort_group": "Attributes", **(d.get("show") or {})}))
    return Attribute(**{**a.__dict__, "hooks": storage.stored(a)})


def module(c: sqlite3.Connection) -> Module:
    rows = c.execute("SELECT id, def FROM attribute_defs ORDER BY at, id").fetchall()
    return Module(CUSTOM, "Your attributes", tuple(_attribute(r[0], json.loads(r[1])) for r in rows))


def disabled(c: sqlite3.Connection) -> set[str]:
    return {r[0] for r in c.execute("SELECT id FROM attribute_modules WHERE enabled = 0")}


def switched_off(c: sqlite3.Connection) -> set[str]:
    """Single attributes root switched off for everyone."""
    return {r[0] for r in c.execute("SELECT id FROM attribute_off")}


def switch(c: sqlite3.Connection, id: str, on: bool) -> None:
    if on:
        c.execute("DELETE FROM attribute_off WHERE id = ?", (id,))
    else:
        c.execute("INSERT OR IGNORE INTO attribute_off (id, at) VALUES (?, ?)", (id, time.time()))
    c.commit()


def _options(type: str, given: dict) -> dict:
    """What root set for a type (its settings: choices, min, max), checked; a DefinitionError says what is wrong."""
    from . import all_types
    t = all_types()[type]
    out: dict = {}
    if "choices" in t.settings:
        names = list(dict.fromkeys(" ".join(str(x).split()) for x in (given.get("choices") or []) if str(x).strip()))
        if not names:
            raise DefinitionError("A choice needs at least one value to choose from.")
        out["choices"] = {x: x for x in names}
    for k in ("min", "max"):
        if k in t.settings and given.get(k) is not None:
            out[k] = given[k] if t.id != "rating" else int(given[k])
    if t.id == "rating":
        out = {"min": out.get("min", 1), "max": out.get("max", 5)}
    if out.get("min") is not None and out.get("max") is not None and out["min"] > out["max"]:
        raise DefinitionError("The lowest value is above the highest.")
    return out


def _taken(c: sqlite3.Connection) -> set[str]:
    """Ids and keys in use: every module's (those switched off too), root's, values kept under an id, the address's words."""
    from . import every_module, reserved
    return ({a.id for m in every_module() for a in m.attributes} | {a.key for m in every_module() for a in m.attributes}
            | {r[0] for r in c.execute("SELECT id FROM attribute_defs")} | {r[0] for r in c.execute("SELECT DISTINCT attr FROM attribute_values")}
            | reserved())


def define(c: sqlite3.Connection, label: str, type: str, on_prompt: bool = False, options: dict | None = None) -> str:
    """A new attribute (its id from its name); a DefinitionError says what is wrong with it."""
    from . import _check, all, all_types
    label = " ".join(label.split())[:40]
    if not label:
        raise DefinitionError("An attribute needs a name.")
    if type not in definable():
        raise DefinitionError(f"An attribute's type is one of: {', '.join(all_types()[t].label for t in definable())}.")
    if any(a.label.lower() == label.lower() for a in all()):
        raise DefinitionError(f"An attribute is named {label} already.")
    options = _options(type, options or {})
    base = SLUG.sub("_", label.lower()).strip("_") or "attribute"
    base = base if base[0].isalpha() else f"a_{base}"
    taken, id, n = _taken(c), base[:40], 2
    while id in taken:
        id, n = f"{base[:36]}_{n}", n + 1
    _check(Attribute(id, label, type, "user", module=CUSTOM, options=options), all_types())
    c.execute("INSERT INTO attribute_defs (id, def, at) VALUES (?, ?, ?)", (id, json.dumps({"label": label, "type": type, "on_prompt": on_prompt, "options": options}), time.time()))
    c.commit()
    return id


def change(c: sqlite3.Connection, id: str, label: str | None = None, on_prompt: bool | None = None, options: dict | None = None) -> None:
    """An attribute root defined, renamed, set on the prompt or not, its choices or bounds changed (its values stay;
    a value no longer among the choices stays until it is given again)."""
    from . import all
    r = c.execute("SELECT def FROM attribute_defs WHERE id = ?", (id,)).fetchone()
    if not r:
        raise DefinitionError("No such attribute of your own.")
    d = json.loads(r[0])
    if label is not None:
        label = " ".join(label.split())[:40]
        if not label:
            raise DefinitionError("An attribute needs a name.")
        if any(a.label.lower() == label.lower() and a.id != id for a in all()):
            raise DefinitionError(f"An attribute is named {label} already.")
        d["label"] = label
    if on_prompt is not None:
        d["on_prompt"] = on_prompt
    if options is not None:
        d["options"] = _options(d["type"], {**d.get("options", {}), **options, "choices": options.get("choices", list((d.get("options") or {}).get("choices") or {}))})
    c.execute("UPDATE attribute_defs SET def = ? WHERE id = ?", (json.dumps(d), id))
    c.commit()


def forget(c: sqlite3.Connection, id: str) -> None:
    """An attribute root defined, gone, with every value given to it (in every space) and where each user showed it."""
    c.execute("DELETE FROM attribute_defs WHERE id = ?", (id,))
    c.execute("DELETE FROM attribute_values WHERE attr = ?", (id,))
    c.execute("DELETE FROM attribute_show WHERE attr = ?", (id,))
    c.execute("DELETE FROM attribute_off WHERE id = ?", (id,))
    c.commit()


def shown(c: sqlite3.Connection, user: int) -> dict[str, dict]:
    """Where this user shows each attribute (only those they changed)."""
    return {r[0]: json.loads(r[1]) for r in c.execute("SELECT attr, show FROM attribute_show WHERE user = ?", (user,))}


def show(c: sqlite3.Connection, user: int, attr: str, values: dict) -> None:
    keep = {k: v for k, v in values.items() if k in Show.__dataclass_fields__ or k == "order"}  # order: its place in every list
    c.execute("INSERT INTO attribute_show (user, attr, show) VALUES (?, ?, ?) ON CONFLICT (user, attr) DO UPDATE SET show = excluded.show",
              (user, attr, json.dumps(keep)))
    c.commit()
