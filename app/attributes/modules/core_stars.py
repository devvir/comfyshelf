"""Stars: yours, else the ones predicted from the automatic aesthetic score (the star cuts, a setting). A filter
counts yours and the predicted ones, or only one of them (starsby: "" both, "me" yours, "auto" predicted). Yours
are kept per space, by content (attribute_values: an image's value of "stars")."""
from __future__ import annotations

from collections import Counter

from .. import Attribute, Hooks, Module, Param, Show
from ..columns import entries, listed, searched


def _sql():
    from ... import query
    return query


def _where(attr, f):
    from ... import prefs, scores
    vals = [int(v) for v in f.picked.get(attr.key) or []]
    if not vals:
        return None
    from ... import users
    by, P = f.extra.get("starsby", ""), users.profile_id()
    yours = f"SELECT target FROM attribute_values WHERE profile = {int(P)} AND attr = 'stars' AND kind = 'image'"
    cuts = [float(x) for x in prefs.now().gallery.scores.star_cuts]
    bounds = lambda k: (cuts[k - 2] if k >= 2 else None, cuts[k - 1] if k <= len(cuts) else None)  # predicted k: aesthetic in [lo, hi)
    rated = f"sha256 IN ({yours})"
    scored = f"sha256 IN (SELECT sha256 FROM scores WHERE model = '{scores.MODEL}' AND aesthetic IS NOT NULL)"
    mine = [k for k in vals if k] if by != "auto" else []
    parts, a = [], []
    if mine:  # as sets of hashes (each subquery read once) rather than looked up row by row
        parts.append(f"sha256 IN ({yours} AND value IN ({','.join('?' * len(mine))}))")
        a += mine
    if by != "me":
        ranges = []
        for k in (k for k in vals if k):
            lo, hi = bounds(k)
            ranges.append(" AND ".join(x for x in ("aesthetic IS NOT NULL", lo is not None and f"aesthetic >= {lo}", hi is not None and f"aesthetic < {hi}") if x))
        if ranges:
            pred = f"sha256 IN (SELECT sha256 FROM scores WHERE model = '{scores.MODEL}' AND (" + " OR ".join(f"({r})" for r in ranges) + "))"
            parts.append(pred if by == "auto" else f"(NOT {rated} AND {pred})")
    if 0 in vals:  # none: neither yours nor predicted (or only the one counted)
        parts.append({"me": f"NOT {rated}", "auto": f"NOT {scored}"}.get(by, f"(NOT {rated} AND NOT {scored})"))
    return "(" + " OR ".join(parts) + ")", a


def _counts_by_stars(c, by: str) -> Counter:
    """Images per stars (yours, else predicted; or only one of them), from the kept counts (counts.py):
    predicted from scores counted by hundredths; a rated image trades its predicted stars for yours."""
    from ... import counts, prefs, users
    cuts = [round(float(x) * 100) for x in prefs.now().gallery.scores.star_cuts]
    star = lambda b: 1 + sum(b >= cut for cut in cuts)
    P = users.profile_id()
    shown, mine = counts.of(c, "image", "shown", P), Counter(counts.of(c, "mine", profile=P))
    if by == "me":
        return mine + Counter({0: shown - sum(mine.values())})
    pred = Counter()
    for b, n in counts.of(c, "aes", profile=P).items():
        pred[star(b)] += n
    pred[0] = shown - sum(pred.values())
    if by == "auto":
        return pred
    rated = Counter()  # the rated images' predicted stars
    for b, n in counts.of(c, "raes", profile=P).items():
        rated[star(b)] += n
    rated[0] = sum(mine.values()) - sum(rated.values())
    pred.subtract(rated)
    return pred + mine


def _values(attr, c, extra):
    return entries([{"v": v, "n": n} for v, n in _counts_by_stars(c, (extra or {}).get("starsby", "")).items() if n], lambda v: "★" * v if v else "none")


def _counts():
    from ... import scores
    from ...counts import SHOWN, Count
    score = f"scores.sha256 = I.sha256 AND scores.model = '{scores.MODEL}'"
    mine = "FROM attribute_values r WHERE r.profile = I.profile AND r.attr = 'stars' AND r.kind = 'image' AND r.target = I.sha256"
    bin_ = f"(SELECT CAST(aesthetic * 100 AS INTEGER) FROM scores WHERE {score} AND aesthetic IS NOT NULL)"
    return (Count("scored", "'done'", f"I.missing = 0 AND EXISTS (SELECT 1 FROM scores WHERE {score})", ("scores",)),
            Count("aes", bin_, SHOWN, ("scores",)),
            Count("raes", bin_, f"{SHOWN} AND EXISTS (SELECT 1 {mine})", ("scores", "attribute_values")),
            Count("mine", f"(SELECT r.value {mine})", SHOWN, ("attribute_values",)))


MODULE = Module("core_stars", "Stars", builtin=True, attributes=(
    Attribute("stars", "Stars", "rating", "user", options={"min": 1, "max": 5, "predicted": True}, show=Show(sidebar=30, panel=True, card=True),
              hooks=Hooks(where=_where, facet=listed(), values=searched(_values), axis=lambda a: _sql().stars_sql(),
                          order=lambda a, f: f"{_sql().stars_sql(f.extra.get('starsby', ''))} DESC, made_at DESC, id DESC",
                          params=(Param("starsby"),), counts=_counts(),
                          tables={"scores": ("I.sha256 = {r}.sha256", ("sha256", "model", "aesthetic")), "attribute_values": ("I.sha256 = {r}.target AND I.profile = {r}.profile AND {r}.attr = 'stars' AND {r}.kind = 'image'",
                                                                                                              ("profile", "attr", "kind", "target", "value"))})),
))
