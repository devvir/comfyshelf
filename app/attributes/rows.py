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
