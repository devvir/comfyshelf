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


NONE, ANY = "(none)", "(any)"  # picked like a value: the images with no value of an attribute, and those with one, whatever it is


def with_none(facet: Callable, has: Callable, kept: bool = True) -> Callable:
    """A facet that also offers the images without a value first (how it reads: the attribute's option "none"), and,
    where the attribute has a name for it (option "any"), those with one. Once something has a value, or it is picked.
    has(attr): SQL over images, and its values: the image has one. Counted among the files listed (their type, with
    their metadata or without), as the values alone would not say how many are left. Not among the attribute's values
    (its values hook): an image is never given them. kept: the count holds until an image or a value changes (False: the
    values are not in attribute_values, whose changes are known)."""
    def run(attr, c, picked: set[str], f) -> dict:
        from .. import counts, users
        from ..states import IMG
        out = facet(attr, c, picked, f)
        if not out["items"] and not picked & {NONE, ANY}:
            return out
        P, meta = users.profile_id(), f.extra.get("meta", "")
        sql, args = has(attr)
        w, a = [f"images.profile = {int(P)}", f"images.missing = {IMG.PRESENT}"], []
        if f.kind != "all":
            w.append("images.kind = ?")
            a.append(f.kind)
        if meta in ("with", "without"):
            w.append(f"images.has_meta = {int(meta == 'with')}")
        first = []
        for value, name, cond in ((NONE, attr.options.get("none") or "none", f"NOT ({sql})"), (ANY, attr.options.get("any"), sql)):
            if name:
                count = lambda cond=cond: c.execute(f"SELECT COUNT(*) FROM images WHERE {' AND '.join(w)} AND {cond}", [*a, *args]).fetchone()[0]  # noqa: E731
                n = counts.kept(c, attr.id, (value, P, f.kind, meta), count) if kept else count()
                first.append({"value": value, "count": n, "label": name})
        return {**out, "items": [*first, *out["items"]]}
    return run


def none_or_any(vals: list[str], sql: str, args: list) -> tuple[list[str], list[str], list]:
    """The picked values without NONE and ANY, and the SQL (each a condition) for those: (values, conditions, args)."""
    parts = [p for v, p in ((NONE, f"NOT ({sql})"), (ANY, sql)) if v in vals]
    return [v for v in vals if v not in (NONE, ANY)], parts, args * len(parts)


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

    numeric = conv in (int, float)

    def where(attr, f):
        vals, spans = [], parse_ranges(f.extra.get(ranges, "")) if ranges else []
        for v in f.picked.get(attr.key) or []:  # a number's picks can be ranges typed in its search ("2-8", "5..7")
            if numeric and RANGE.fullmatch(str(v)):
                spans += parse_spans(str(v))
                continue
            try:
                vals.append(conv(v))
            except ValueError:  # typed, and not a number: matches nothing
                pass
        if not vals and not spans:
            return ("0", []) if f.picked.get(attr.key) else None
        parts = [f"{col} IN ({','.join('?' * len(vals))})"] if vals else []
        parts += [f"{col} BETWEEN ? AND ?"] * len(spans)
        return "(" + " OR ".join(parts) + ")", vals + [n for r in spans for n in r]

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
    return Hooks(where=where, facet=facet, values=searched(values), axis=lambda a: col, key=sorting.column(col, numeric), spans=numeric and not value,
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
RANGE = __import__("re").compile(r"\s*-?\d*\.?\d+\s*(?:-|\.\.|to)\s*-?\d*\.?\d+\s*")  # one range, as a pick: "2-8", "5..7.5"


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
