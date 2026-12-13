"""An attribute kept in a column of images (how an image was made: model, seed, steps...): its filter, its values
with their counts (counts.py keeps them), its axis. A module builds its column attributes' hooks with column()."""
from __future__ import annotations

from collections.abc import Callable

from . import Hooks, Param


def rows(c, col: str, order: str = "last DESC", limit: int | None = None, values: list[str] | None = None) -> list:
    """A counted column's values with their image counts (counts.py): ordered, only the first few, or only these."""
    from .. import users
    if values is not None:  # as typed in the address: numbers as numbers
        num = lambda v: int(v) if v.lstrip("-").isdigit() else float(v) if v.replace(".", "", 1).lstrip("-").isdigit() else v
        vals = [num(v) for v in values]
        return c.execute(f"SELECT value v, n, last FROM counts WHERE profile = ? AND key = ? AND value IN ({','.join('?' * len(vals))})",
                         [users.profile_id(), col, *vals]).fetchall() if vals else []
    return c.execute(f"SELECT value v, n, last FROM counts WHERE profile = ? AND key = ? ORDER BY {order}" + (" LIMIT ?" if limit else ""),
                     [users.profile_id(), col] + ([limit] if limit else [])).fetchall()


def entries(rows_, label: Callable = lambda v: None) -> list[dict]:
    """Values with their counts (rows of v, n), labelled."""
    return [{"value": r["v"], "count": r["n"], "label": label(r["v"])} for r in rows_]


def listed(limit: int | None = None) -> Callable:
    """A facet from every value (the attribute's values hook): the first few (all, without a limit) and the picked."""
    def facet(attr, c, picked: set[str], f) -> dict:
        everything = attr.hooks.values(attr, c, "", False, f.extra)
        items = everything[:limit] + [o for o in everything[limit:] if str(o["value"]) in picked] if limit else list(everything)
        return {"items": attr.hooks.sort(items), "total": len(everything)}
    return facet


def searched(values: Callable) -> Callable:
    """A values hook that also searches labels and values (q)."""
    def run(attr, c, q: str = "", unnamed: bool = False, extra: dict | None = None) -> list[dict]:
        out = values(attr, c, extra or {})
        ql = q.strip().casefold()
        return [o for o in out if ql in str(o["value"]).casefold() or ql in str(o.get("label") or "").casefold()] if ql else out
    return run


def column(col: str, conv: Callable = str, limit: int | None = None, order: str = "last DESC", label: Callable | None = None,
           ranges: str = "", value: str = "", watch: tuple[str, ...] = ()) -> Hooks:
    """Hooks for an attribute in a column: picked values (any of them), and with ranges the Param of that name
    ("2-8,100": from, to); its sidebar values the most recent few (limit; all of them without one).
    value: for an attribute worked out from columns (dimensions, from width and height): the SQL over the image I
    (NULL: no value), counted under the name col; watch: the columns it reads."""
    from ..counts import SHOWN, Count
    named = (lambda al: (lambda v: label(al, v))) if label else (lambda al: (lambda v: None))
    counted, key = value or f"I.{col}", col
    if value:
        col = "(" + value.replace("I.", "") + ")"  # in a filter, over the images themselves

    def where(attr, f):
        vals = f.picked.get(attr.key) or []
        spans = parse_ranges(f.extra.get(ranges, "")) if ranges else []
        if not vals and not spans:
            return None
        parts = [f"{col} IN ({','.join('?' * len(vals))})"] if vals else []
        parts += [f"{col} BETWEEN ? AND ?"] * len(spans)
        return "(" + " OR ".join(parts) + ")", [conv(v) for v in vals] + [n for r in spans for n in r]

    def values(attr, c, extra):
        from .. import db
        return entries(rows(c, key, order), named(db.aliases(c)))

    def facet(attr, c, picked: set[str], f) -> dict:
        from .. import db, users
        if not limit:
            return listed()(attr, c, picked, f)
        lab = named(db.aliases(c))
        items = entries(rows(c, key, order, limit=limit), lab)
        have = {str(o["value"]) for o in items}
        items += entries(rows(c, key, values=sorted(picked - have)), lab)
        total = c.execute("SELECT COUNT(*) FROM counts WHERE profile = ? AND key = ?", (users.profile_id(), key)).fetchone()[0]
        return {"items": attr.hooks.sort(items), "total": total}

    from . import sorting
    return Hooks(where=where, facet=facet, values=searched(values), axis=lambda a: col, key=sorting.column(col, conv in (int, float)),
                 params=(Param(ranges, check=parse_ranges, narrows=True),) if ranges else (), counts=(Count(key, counted, SHOWN, newest=True),), watch=watch or (key,))


def parse_ranges(spec: str) -> list[tuple[int, int]]:
    """'2-8,100,2300-2400' -> [(2, 8), (100, 100), (2300, 2400)]; a 400 if it isn't that."""
    from fastapi import HTTPException

    from ..query import parse_seeds
    try:
        return parse_seeds(spec)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


SPAN = r"\s*(-?\d*\.?\d+)\s*(?:(?:-|\.\.|to)\s*(-?\d*\.?\d+)\s*)?"


def parse_spans(spec: str) -> list[tuple[float, float]]:
    """'0.2, 0-0.3, -1..-0.5' -> [(0.2, 0.2), (0.0, 0.3), (-1.0, -0.5)]: values and ranges of decimal numbers; a 400
    if it isn't that."""
    import re

    from fastapi import HTTPException
    out = []
    for part in filter(str.strip, spec.split(",")):
        m = re.fullmatch(SPAN, part)
        if not m:
            raise HTTPException(400, f'"{part.strip()}" is not a number or a range.')
        lo = float(m.group(1)); hi = float(m.group(2)) if m.group(2) is not None else lo
        out.append((min(lo, hi), max(lo, hi)))
    return out
