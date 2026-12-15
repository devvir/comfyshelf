"""Matching what is typed, as the page does (web/src/lib/match.ts): every word typed must be in the text, in any
order and any case; a word with "/" matches the parts of a path in order, each anywhere in its part and parts
skipped between them, so "out/dre" finds "outdoors/dresses"."""
from __future__ import annotations

import re
from collections.abc import Callable


def _word(w: str) -> Callable[[str], bool]:
    if "/" not in w:
        return lambda t: w in t
    r = re.compile(r"\S*/\S*".join(re.escape(p) for p in w.split("/")))
    return lambda t: w in t or r.search(t) is not None


def matcher(q: str) -> Callable[[str], bool]:
    """A test for texts already folded (casefold): every word of q in it. Compiled once for a search over many."""
    words = [_word(w) for w in q.casefold().split()]
    return lambda t: all(m(t) for m in words)


def like(q: str) -> str:
    """The SQL LIKE pattern for q as one phrase (casefolded): "out/dre" as %out%/%dre%, so the parts of a path
    match as in matcher, at the cost of the LIKE that was there."""
    return "%" + "%/%".join(q.casefold().split("/")) + "%"
