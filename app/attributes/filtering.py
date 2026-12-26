"""The gallery's filter, from the registry: each attribute's filter (its hooks.where) narrows the images; the
search box and the exact prompt in focus are the filter's own. The address it is read from (/api/images?...) has
a list per attribute (its key) and the extra values attributes read (Param: seed ranges, all or any...)."""
from __future__ import annotations

import inspect
import re
from dataclasses import dataclass, field

from fastapi import Query, Request

from .. import attributes, matching

DEFAULT_KIND = "images"  # the gallery lists one kind of file at a time: images unless asked (core_status: Type)
HASH_RE = re.compile(r"(#?)([0-9a-f]{6,64})…?", re.I)  # (…: as the side panel shows a file's, cut short)
SURELY = 16  # hex digits: that many are a hash and never a word or a seed ("facade", 20251225)


def _starts(column: str, h: str) -> tuple[str, list]:
    """SQL for a hash that starts so: a stretch of its order, which an index can give (no index can for LIKE)."""
    return f"({column} >= ? AND {column} < ?)", [h, h + "g"]


def hash_match(column: str, hashes: list[str]) -> tuple[str, list]:
    """SQL for rows whose hash is one of these, each given whole or as its start (the short form)."""
    parts, args = [], []
    for h in hashes:
        h = h.lstrip("#").lower()
        if len(h) >= 64:
            parts.append(f"{column} = ?"); args.append(h)
        else:
            sql, a = _starts(column, h)
            parts.append(sql); args += a
    return "(" + " OR ".join(parts) + ")" if parts else "0", args


@dataclass
class Filter:
    """Everything that narrows the image list: the values picked per attribute, the extra values attributes read
    (extra), the search box (q), the exact prompt (focus), and the missing files instead of the present ones."""
    picked: dict[str, list[str]] = field(default_factory=dict)
    extra: dict = field(default_factory=dict)
    q: str = ""
    focus: str = ""
    missing: bool = False

    @property
    def kind(self) -> str:
        """The kind of file listed (the Type filter): images unless asked."""
        return self.extra.get("kind") or DEFAULT_KIND

    # what older callers read
    @property
    def values(self) -> dict[str, list[str]]:
        return self.picked

    @property
    def starsby(self) -> str:
        return self.extra.get("starsby", "")

    def keys(self, sort: str, desc: bool | None = None) -> list[tuple[str, bool, bool]]:
        """The gallery's order, as what it compares, first to last: (SQL over an image, falling, images without a
        value last either way). By an attribute (its key hook, sorting.py), rising or falling. "new" and "old" are
        the generated time, falling and rising (the names of before). An attribute that cannot sort: the newest
        first."""
        from . import sorting
        if sort in ("new", "old", ""):
            sort, desc = sorting.DEFAULT, sort != "old" if desc is None else desc
        a = attributes.by_key(sort)
        if not a or not a.hooks.key:
            return [("made_at", True, False), ("id", True, False)]
        desc = True if desc is None else desc
        if a.id == sorting.DEFAULT:  # its own index, both ways
            return [("made_at", desc, False), ("id", desc, False)]
        return [(a.hooks.key(a, self, desc), desc, True), ("made_at", True, False), ("id", True, False)]

    def order(self, sort: str, desc: bool | None = None) -> str:
        """The gallery's order, as an ORDER BY (keys)."""
        return ", ".join(f"{k} {'DESC' if d else 'ASC'}{' NULLS LAST' if last else ''}" for k, d, last in self.keys(sort, desc))

    def where(self) -> tuple[str, list]:
        from .. import users
        from .modules import core_name
        w, a = ["profile = ?"], [users.profile_id()]  # the request's space
        for attr in attributes.all():
            if not attributes.applies(attr, self.kind):  # (its values stay picked for when that kind is listed again)
                continue
            got = attr.hooks.where(attr, self) if attr.hooks.where else None
            if got:
                w.append(got[0])
                a += got[1]
        q = self.q.strip()
        if q:
            m, ways = HASH_RE.fullmatch(q), []
            if m:  # a hash or its start: a file's own (sha256), or its prompt's
                ways += [_starts(col, m.group(2).lower()) for col in ("sha256", "prompt_hash")]
                sql, vals = _starts("a.sha256", m.group(2).lower())  # or one of the files it was made from (artifacts.py)
                ways.append((f"id IN (SELECT i.id FROM artifacts a JOIN images i ON i.job = a.job WHERE {sql})", vals))
            if not m or not (m.group(1) or len(m.group(2)) >= SURELY):  # (a few hex letters may be a word too)
                ways.append(("fold(positive) LIKE ? OR fold(negative) LIKE ? OR fold(path) LIKE ?",  # in any case, accented letters too
                             [matching.like(q)] * 3))  # "out/dre": the parts of a path (matching.py)
                ways.append(core_name.named(matching.like(q)))
            w.append("(" + " OR ".join(sql for sql, _ in ways) + ")")
            a += [v for _, vals in ways for v in vals]
        if self.focus:
            hw, ha = hash_match("prompt_hash", [self.focus])
            w.append(hw)
            a += ha
        return " AND ".join(w), a


def dependency():
    """A FastAPI dependency reading a Filter from the address: one list per attribute that filters, the extra
    values they read, and the filter's own (q, focus, missing). Its signature is built from the registry, so a new
    attribute's filter is in the API (and its types) at once."""
    attrs = [a for a in attributes.all() if a.hooks.where]
    lists = [a.key for a in attrs if a.hooks.picks]
    extras = {p.name: p for a in attrs for p in a.hooks.params}
    P = inspect.Parameter
    params = [P(k, P.KEYWORD_ONLY, default=Query(None), annotation=list[str]) for k in lists]
    params += [P(p.name, P.KEYWORD_ONLY, default=p.default, annotation=p.kind) for p in extras.values()]
    params += [P("q", P.KEYWORD_ONLY, default="", annotation=str), P("missing", P.KEYWORD_ONLY, default=False, annotation=bool),
               P("focus", P.KEYWORD_ONLY, default="", annotation=str), P("request", P.KEYWORD_ONLY, annotation=Request)]

    def read(**kw) -> Filter:
        for p in extras.values():
            if p.check and kw[p.name]:
                p.check(kw[p.name])
        picked, extra = {k: kw[k] for k in lists if kw.get(k)}, {k: kw[k] for k in extras}
        qp = kw["request"].query_params  # attributes added since the app started (root defined them): read as they come
        for a in attributes.all():
            if a.hooks.where and a.hooks.picks and a.key not in lists and qp.getlist(a.key):
                picked[a.key] = qp.getlist(a.key)
            for p in a.hooks.params:
                if p.name not in extras:
                    extra[p.name] = qp.get(p.name, p.default)
        return Filter(picked, extra, kw["q"], kw["focus"], kw["missing"])
    read.__signature__ = inspect.Signature(params)  # type: ignore[attr-defined]
    return read


def axis_sql(key: str) -> str | None:
    """An attribute's value over images, for compare axes and groups (None: not an axis)."""
    a = attributes.by_key(key)
    return a.hooks.axis(a) if a and a.hooks.axis else None
