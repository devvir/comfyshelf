"""The gallery in rows (a grouped Grid, the Matrix's rows): the rows in the gallery's order, and pages of whole rows.

A row is the images with the same values of its fields (a prompt; a prompt and a model). It takes its place from
the image at the edge its order starts from: sorted by when generated and descending, its newest image; ascending,
its oldest; by stars descending, its best. Ties are broken as between images: by when generated, the edge image's id; otherwise the row with the newer images
first.

A page holds whole rows, added in order until it has at least min_rows rows and at least min_images images: never
half a row, so a row's images are always side by side. The ranking is kept until the library changes."""
from __future__ import annotations

from .. import counts
from . import by_key, sorting
from .filtering import axis_sql

SEP = "char(31)"  # between the fields' values in a row's key: no name holds it


def row_sql(fields: list[str]) -> str | None:
    """SQL: an image's row, as one text (None: a field that is not an axis)."""
    parts = [axis_sql(k) for k in fields]
    if not parts or any(p is None for p in parts):
        return None
    return f" || {SEP} || ".join(f"coalesce(CAST({p} AS TEXT), '')" for p in parts)


def _edge(f, sort: str, desc: bool) -> str:
    """SQL: the aggregate that gives a row its place (the edge image's value)."""
    if sort in ("new", "old", ""):
        sort, desc = sorting.DEFAULT, sort != "old"
    a = by_key(sort)
    key = a.hooks.key(a, f, desc) if a and a.hooks.key else "made_at"
    return f"{'max' if desc else 'min'}({key})"


def _key(sort: str) -> str:
    return sorting.DEFAULT if sort in ("new", "old", "") else sort


def _image_key(f, key: str, desc: bool) -> str:
    """SQL: what an image sorts by for an attribute (its value as the gallery arranges it, when it has no sort key)."""
    a = by_key(key)
    return a.hooks.key(a, f, desc) if a and a.hooks.key else (axis_sql(key) or "made_at")


def _by_own_field(c, f, where: str, args: list, fields: list[str], sort: str, desc: bool, row: str, tie: str) -> list:
    """Rows sorted by one of their own fields: each value of it takes its place from the edge image of all the rows
    that have it, so they stay together (the prompt's rows, whatever else they differ by, side by side, also when a
    prompt stands for several similar ones). Among them, the other fields in their own order (8 steps before 10),
    then as rows tie otherwise."""
    d = "DESC" if desc else "ASC"
    own = axis_sql(sort)
    rest = [k for k in fields if k != sort]
    others = "".join(f", min({_image_key(f, k, False)}) AS o{i}" for i, k in enumerate(rest))
    then = "".join(f"o{i} ASC NULLS LAST, " for i in range(len(rest)))
    return [(r[0], r[1]) for r in c.execute(
        f"""SELECT rk, n FROM (SELECT {row} AS rk, {own} AS av, {tie.split(' ')[0]} AS t, count(*) AS n{others}
                               FROM images WHERE {where} GROUP BY rk) x
            JOIN (SELECT {own} AS v, {'max' if desc else 'min'}({_image_key(f, sort, desc)}) AS r FROM images WHERE {where} GROUP BY v) y
              ON x.av IS y.v
            ORDER BY r {d} NULLS LAST, av, {then}t {tie.split(' ')[1]}, rk""", args + args)]


def ranked(c, f, where: str, args: list, fields: list[str], sort: str, desc: bool) -> list[tuple[str, int]]:
    """Every row of the filtered images, in order: (its key, how many images)."""
    row = row_sql(fields)
    if row is None:
        return []
    d = "DESC" if desc else "ASC"

    # ties as images break them (filtering.order): by when generated, the edge image's id the same way; otherwise
    # the row with the newer images first
    by_time = _edge(f, sort, desc).endswith("(made_at)")
    tie = f"{'max' if desc else 'min'}(id) {d}" if by_time else "max(made_at) DESC"

    def work():
        if _key(sort) in fields:  # sorted by one of the row's own fields: its rows together (_by_own_field)
            return _by_own_field(c, f, where, args, fields, _key(sort), desc, row, tie)
        return [(r[0], r[1]) for r in c.execute(
            f"""SELECT rk, n FROM (SELECT {row} AS rk, {_edge(f, sort, desc)} AS r, {tie.split(' ')[0]} AS t, count(*) AS n
                                   FROM images WHERE {where} GROUP BY rk)
                ORDER BY r {d} NULLS LAST, t {tie.split(' ')[1]}, rk""", args)]
    # kept until anything in the library changes: images, any attribute's values, new scores, the star cuts
    from .. import prefs
    now = None if c.in_transaction else (tuple(tuple(r) for r in c.execute("SELECT name, n FROM stamps")),
                                         c.execute("SELECT max(at) FROM scores").fetchone()[0], tuple(prefs.now().gallery.scores.star_cuts))
    return counts.kept_as(now, ("rows", where, tuple(args), row, sort, desc), work)  # row: the fields as this user reads them (similar prompts as one)


def pages(rows: list[tuple[str, int]], min_rows: int, min_images: int) -> list[tuple[int, int]]:
    """Where each page starts and ends among the rows: whole rows, until both minimums are met."""
    out, start, n = [], 0, 0
    for i, (_, k) in enumerate(rows):
        n += k
        if i + 1 - start >= min_rows and n >= min_images:
            out.append((start, i + 1))
            start, n = i + 1, 0
    if start < len(rows):
        out.append((start, len(rows)))
    return out or [(0, 0)]
