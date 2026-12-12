"""Prompts that are nearly the same, shown as one: where the gallery arranges images by prompt (a group, the Matrix's
rows and columns), prompts a few characters apart share a row. How many characters is each user's own setting
(gallery.prompts.similar; 0: every prompt on its own). Filters, the prompt navigator and stacks keep exact prompts.

Two prompts are similar when changing one into the other takes at most that many single characters added, removed
or replaced, counted over the positive and the negative prompt together. Similar prompts chain: with A like B and B
like C, the three are one group, named after its oldest prompt.

The groups of a space are worked out once and kept until the space knows another prompt. A query reads them through
the SQL function prompt_kin (register), so the rows are ranked and paged by the database like any other field."""
from __future__ import annotations

import sqlite3

from rapidfuzz.distance import Levenshtein

from . import prefs, users

SETTING = "gallery.prompts.similar"
_kept: dict[tuple[int, int], tuple[tuple, dict[str, tuple[str, int]]]] = {}  # (space, characters) -> (as of, {hash: (its group's prompt, prompts in the group)})


def limit() -> int:
    """How many characters apart the request's user still calls the same prompt."""
    return int(prefs.mine(SETTING) or 0)


def clusters(texts: dict[str, str], chars: int) -> list[list[str]]:
    """The keys whose texts are within chars of each other, directly or through others: each group of two or more."""
    order = sorted(texts, key=lambda k: len(texts[k]))  # only texts of nearly one length can be that close
    head = {k: k for k in order}

    def top(k: str) -> str:
        while head[k] != k:
            head[k] = k = head[head[k]]
        return k

    for i, p in enumerate(order):
        a = texts[p]
        for q in order[i + 1:]:
            b = texts[q]
            if len(b) - len(a) > chars:
                break
            if top(p) != top(q) and Levenshtein.distance(a, b, score_cutoff=chars) <= chars:
                head[top(q)] = top(p)
    out: dict[str, list[str]] = {}
    for k in order:
        out.setdefault(top(k), []).append(k)
    return [g for g in out.values() if len(g) > 1]


def groups(c: sqlite3.Connection, profile: int, chars: int) -> dict[str, tuple[str, int]]:
    """A space's prompts that have similar ones: each one's group (its oldest prompt) and how many prompts it holds."""
    if chars <= 0:
        return {}
    now = tuple(c.execute("SELECT count(*), max(rowid) FROM prompts WHERE profile = ?", (profile,)).fetchone())
    hit = _kept.get((profile, chars))
    if hit and hit[0] == now:
        return hit[1]
    rows = c.execute("SELECT hash, text, negative, first_seen FROM prompts WHERE profile = ?", (profile,)).fetchall()
    age = {r["hash"]: (r["first_seen"] or 0, r["hash"]) for r in rows}
    out = {}
    for g in clusters({r["hash"]: (r["text"] or "") + "\x1f" + (r["negative"] or "") for r in rows}, chars):
        first = min(g, key=age.__getitem__)
        out.update({h: (first, len(g)) for h in g})
    _kept[(profile, chars)] = (now, out)
    return out


def mine(c: sqlite3.Connection) -> dict[str, tuple[str, int]]:
    """The groups as the request's user sees them, in the request's space."""
    return groups(c, users.profile_id(), limit())


def axis() -> str:
    """SQL: an image's prompt as the gallery arranges by it (its group's prompt, or its own). The groups are made
    ready here, when the query is written: the function only looks them up."""
    from . import db
    chars = limit()
    if chars <= 0:
        return "prompt_hash"
    groups(db.connect(), users.profile_id(), chars)
    return f"prompt_kin(profile, prompt_hash, {chars})"


def _kin(profile: int, h: str | None, chars: int) -> str | None:
    hit = _kept.get((profile, chars))
    g = hit[1].get(h) if hit and h else None
    return g[0] if g else h


def register(conn: sqlite3.Connection) -> None:
    conn.create_function("prompt_kin", 3, _kin)
