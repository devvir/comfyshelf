"""Everything ComfyShelf tells a language model, or adds to what a video model reads, as texts its user can read and change
(notes/texts.md). Whoever uses a text asks for it here: a set declares its entries with ComfyShelf's own words, and of() gives
them as the space has them now.

A set is a Texts: in the TEXTS of a module of this folder (found by file name), or of an extension. A new one is a new file."""
from __future__ import annotations

import importlib
import json
import pkgutil
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class Field:
    """One of the texts an entry has."""
    id: str
    label: str
    tip: str = ""
    lines: bool = True         # more than one line of text


@dataclass(frozen=True)
class Entry:
    id: str
    label: str
    values: Mapping[str, str]  # by field
    group: str = ""
    tip: str = ""              # when it is used
    holes: Mapping[str, str] = field(default_factory=dict)  # a name in braces: what is put there
    off: bool = False          # not used


@dataclass(frozen=True)
class Texts:
    id: str                    # "movies.kinds": an extension's begin with its own id
    label: str
    group: str                 # its heading: "Movies"
    fields: tuple[Field, ...]
    entries: Callable[[], list[Entry]]  # ComfyShelf's own
    tip: str = ""
    order: int = 100
    fixed: bool = True         # ComfyShelf's own are the same while it runs (not: read from files each time)
    grows: str = ""            # what an entry of the user's own is called ("movie type"); "": none can be added
    switches: bool = False     # an entry can be switched off
    always: Callable[[], str] = staticmethod(lambda: "")  # what is added whatever the texts say
    why: str = ""              # why, and what changes it
    check: Callable[[Mapping[str, str]], str | None] = staticmethod(lambda _values: None)  # why these cannot be used, as a sentence


LONGEST = 40_000
_whole: dict[tuple, dict[str, Entry]] = {}  # what of() worked out, by (space, set), for sets that are fixed
_changes: dict[int, dict[str, dict[str, dict]]] = {}  # by space, as read: {set: {entry: row}}; forgotten when one is changed


def sets() -> dict[str, Texts]:
    """Every set, in the order they are shown."""
    from .. import extensions
    ours = [t for m in pkgutil.iter_modules(__path__) for t in getattr(importlib.import_module(f"{__name__}.{m.name}"), "TEXTS", ())]
    theirs = [t for e, t in extensions.of("TEXTS") if isinstance(t, Texts) and t.id.startswith(f"{e.id}.")]
    return {t.id: t for t in sorted([*ours, *theirs], key=lambda t: t.order)}


def _changed(space: int) -> dict[str, dict[str, dict]]:
    if space not in _changes:
        from .. import db
        got: dict[str, dict[str, dict]] = {}
        for r in db.connect().execute("SELECT * FROM texts WHERE profile = ? ORDER BY at", (space,)):
            got.setdefault(r["of"], {})[r["entry"]] = {"own": bool(r["own"]), "label": r["label"], "group": r["grp"], "values": json.loads(r["vals"]), "off": bool(r["off"])}
        _changes[space] = got
    return _changes[space]


def of(t: Texts, over: Mapping[str, Mapping[str, str]] | None = None, off: bool = False) -> dict[str, Entry]:
    """A set's entries as the space the work is for has them. over: changes on top, by "set/entry" (a movie's own). off: those
    switched off too."""
    from .. import users
    space = users.profile_id()
    if not t.fixed or (space, t) not in _whole:
        _whole[space, t] = _worked_out(t, _changed(space).get(t.id, {}))
    out = _whole[space, t]
    mine = {k: over[f"{t.id}/{k}"] for k in out if f"{t.id}/{k}" in over} if over else {}
    if mine:
        out = {**out, **{k: replace(out[k], values={**out[k].values, **{f: v for f, v in m.items() if f in out[k].values and isinstance(v, str)}}) for k, m in mine.items()}}
    return out if off else {k: e for k, e in out.items() if not e.off}


def _worked_out(t: Texts, changes: dict[str, dict]) -> dict[str, Entry]:
    out = {e.id: e for e in t.entries()}
    for id, c in changes.items():
        was = out.get(id)
        if was:
            out[id] = replace(was, values={**was.values, **c["values"]}, off=c["off"])
        elif c["own"]:
            out[id] = Entry(id, c["label"] or id, {f.id: c["values"].get(f.id, "") for f in t.fields}, c["group"] or "Yours", off=c["off"])
    return out


def fill(text: str, holes: Mapping[str, object]) -> str:
    """A text with its holes filled. Braces around anything else stay. A line whose holes all have nothing to say is left out:
    "Pace: {pace}" with no pace."""
    out = []
    for line in text.split("\n"):
        had = [str(holes[m[1]]) for m in re.finditer(r"\{(\w+)\}", line) if m[1] in holes]
        if had and not any(x.strip() for x in had):
            continue
        out.append(re.sub(r"\{(\w+)\}( ?)", lambda m: m[0] if m[1] not in holes else str(holes[m[1]]) + m[2] if str(holes[m[1]]).strip() else "", line).rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


# ---------------------------------------------------------------- changed
class Wrong(ValueError):
    """What was asked cannot be, as a sentence."""


def _tell(space: int) -> None:
    from .. import events
    _changes.pop(space, None)
    for k in [k for k in _whole if k[0] == space]:
        _whole.pop(k, None)
    events.emit("texts.changed", space)


def _clean(t: Texts, values: Mapping[str, str]) -> dict[str, str]:
    known = {f.id for f in t.fields}
    got = {k: v.replace("\r\n", "\n").strip() for k, v in values.items() if k in known}
    if any(len(v) > LONGEST for v in got.values()):
        raise Wrong(f"A text can have up to {LONGEST:,} characters.")
    return got


def put(space: int, id: str, entry: str, values: Mapping[str, str], label: str | None = None, group: str | None = None, off: bool | None = None) -> None:
    """An entry changed: only what differs from ComfyShelf's is kept, so the rest follows it."""
    from .. import db
    t = _set(id)
    first, was = {e.id: e for e in t.entries()}.get(entry), _changed(space).get(id, {}).get(entry)
    if first is None and not (was and was["own"]):
        raise Wrong("That text no longer exists.")
    now = {**(was["values"] if was else {}), **_clean(t, values)}
    if why := t.check({**(first.values if first else {}), **now}):
        raise Wrong(why)
    if first:
        now = {k: v for k, v in now.items() if v != first.values.get(k, "").strip()}
    quiet = bool(off) if off is not None and t.switches else bool(was and was["off"])
    c = db.connect()
    if first and not now and quiet == first.off:
        c.execute("DELETE FROM texts WHERE profile = ? AND of = ? AND entry = ?", (space, id, entry))
    else:
        c.execute("""INSERT INTO texts (profile, of, entry, own, label, grp, vals, off, at) VALUES (?,?,?,?,?,?,?,?,?)
                     ON CONFLICT (profile, of, entry) DO UPDATE SET label = excluded.label, grp = excluded.grp, vals = excluded.vals, off = excluded.off""",
                  (space, id, entry, int(first is None), _name(label) or (was or {}).get("label"), _name(group) or (was or {}).get("group"), json.dumps(now, ensure_ascii=False), int(quiet), time.time()))
    c.commit()
    _tell(space)


def add(space: int, id: str, label: str, values: Mapping[str, str], group: str = "") -> str:
    """An entry of the user's own. Its id."""
    from .. import db
    t = _set(id)
    if not t.grows:
        raise Wrong("Nothing can be added there.")
    if not _name(label):
        raise Wrong("Give it a name.")
    now = _clean(t, values)
    if why := t.check(now):
        raise Wrong(why)
    c = db.connect()
    taken = {e.id for e in t.entries()} | set(_changed(space).get(id, {}))
    stem = "own_" + (re.sub(r"\W+", "_", label.lower()).strip("_")[:24] or "text")
    entry = next(x for x in (stem, *(f"{stem}_{n}" for n in range(2, 10_000))) if x not in taken)
    c.execute("INSERT INTO texts (profile, of, entry, own, label, grp, vals, at) VALUES (?,?,?,1,?,?,?,?)", (space, id, entry, _name(label), _name(group), json.dumps(now, ensure_ascii=False), time.time()))
    c.commit()
    _tell(space)
    return entry


def drop(space: int, id: str, entry: str) -> None:
    """An entry as ComfyShelf has it again; one of the user's own gone."""
    from .. import db
    c = db.connect()
    c.execute("DELETE FROM texts WHERE profile = ? AND of = ? AND entry = ?", (space, _set(id).id, entry))
    c.commit()
    _tell(space)


def _set(id: str) -> Texts:
    t = sets().get(id)
    if t is None:
        raise Wrong("Those texts no longer exist.")
    return t


def _name(x: str | None) -> str | None:
    return re.sub(r"\s+", " ", x).strip()[:80] or None if x else None


def shown(space: int, only: str = "") -> list[dict]:
    """The sets as the page edits them. only: those of one group of ids ("movies": movies.kinds, movies.writer...)."""
    out = []
    for t in sets().values():
        if only and not t.id.startswith(f"{only}."):
            continue
        changes, first = _changed(space).get(t.id, {}), {e.id: e for e in t.entries()}
        out.append({"id": t.id, "label": t.label, "group": t.group, "tip": t.tip, "grows": t.grows, "switches": t.switches, "always": t.always(), "why": t.why,
                    "fields": [{"id": f.id, "label": f.label, "tip": f.tip, "lines": f.lines} for f in t.fields],
                    "entries": [{"id": e.id, "label": e.label, "group": e.group, "tip": e.tip, "holes": [{"name": k, "is": v} for k, v in e.holes.items()], "off": e.off, "own": e.id not in first,
                                 "changed": e.id in first and e.id in changes, "values": dict(e.values), "first": dict(first[e.id].values) if e.id in first else None}
                                for e in of(t, off=True).values()]})
    return out
