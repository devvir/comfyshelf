"""Similar: the gallery narrowed to the images that look like one, the closest first (app/looks: the measures of
likeness). The address names the image (like), the measure (likeby) and how close counts (likecut, 0-100; left out:
the user's setting for that measure). Sorted by "similar", the closest come first."""
from __future__ import annotations

from fastapi import HTTPException

from ... import db, looks, users
from .. import Attribute, Hooks, Module, Param, Show

ID = "similar"
BY = "content"  # the measure, unless another is named


def _asked(f) -> tuple[str, float] | None:
    """The comparison a filter asks for, made ready: (its name for look_close, how close counts). None: no image
    named, or nothing is kept of it yet by that measure (then nothing is like it)."""
    like = str(f.extra.get("like") or "")
    if not like:
        return None
    by = str(f.extra.get("likeby") or BY)
    name = looks.compare(db.connect(), users.profile_id(), int(like), by)
    cut = f.extra.get("likecut")
    return (name or "", float(cut) if str(cut or "") != "" else float(looks.cut(by)))


def _where(attr, f):
    got = _asked(f)
    if got is None:
        return None
    return "look_close(id, ?) >= ?", [got[0], got[1]]


def _key(attr, f, desc):
    got = _asked(f)
    return f"look_close(id, '{got[0]}')" if got and got[0] else "NULL"  # (the name is made of numbers and a measure's id)


def _number(lo: float, hi: float):
    def check(v):
        try:
            ok = lo <= float(v) <= hi
        except (TypeError, ValueError):
            ok = False
        if not ok:
            raise HTTPException(400, f"A number from {lo:g} to {hi:g} was expected, not “{v}”.")
    return check


def _measure(v):
    if looks.get(str(v)) is None:
        raise HTTPException(400, f"There is no measure “{v}”. The measures: {', '.join(m.id for m in looks.all())}.")


MODULE = Module("core_similar", "Similar images", builtin=True, required=True, attributes=(
    # sorted by while "Similar" is on (the page asks for it then); not one of the Sort list's own entries
    Attribute(ID, "Similarity", "number", "system", required=True, fixed=True, show=Show(),
              hooks=Hooks(where=_where, key=_key, picks=False,
                          params=(Param("like", check=_number(1, 2**62), narrows=True), Param("likeby", check=_measure), Param("likecut", check=_number(0, 100))))),
))
