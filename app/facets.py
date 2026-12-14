"""Values for the sidebar filters (each attribute's facet hook: app/attributes), and per-prompt counts for the prompt
navigator."""
from __future__ import annotations

from . import attributes, counts, db, labels, users
from .query import ImageFilter, axis_sql
from .states import JOB

def _faceted() -> list:
    return [a for a in attributes.all() if a.hooks.facet]


def keys() -> list[str]:
    """The attributes with values to list (the sidebar's, the prompt navigator's)."""
    return [a.key for a in _faceted()]


def all_values(c, key: str, q: str = "", unnamed: bool = False, starsby: str = "") -> list[dict]:
    """Every value of one attribute, most recently used first (or as its module orders them); q searches them.
    What the sidebar shows is picked by that; lists are shown sorted (alphabetical())."""
    a = attributes.by_key(key)
    return a.hooks.values(a, c, q, unnamed, {"starsby": starsby}) if a and a.hooks.values else []


def alphabetical(items: list[dict], key: str) -> list[dict]:
    """Values as they're read: the attribute's own order (A-Z by name, numbers by value, best first...)."""
    a = attributes.by_key(key)
    return a.hooks.sort(items) if a and a.hooks.sort else items


def sidebar(c, f) -> dict:
    """Per attribute with values: the most recent few plus the picked ones, and totals."""
    out = {"values": {a.key: a.hooks.facet(a, c, set(f.picked.get(a.key, [])), f) for a in _faceted()}}
    out |= totals(c)
    out["scores"] = {**out["scores"], "status": db.get_setting(c, "scores_status") or ""}
    return out


def totals(c) -> dict:
    """The sidebar's other numbers: unnamed prompts, every alias, image counts, how many are scored."""
    P = users.profile_id()
    n = dict(c.execute("SELECT value, n FROM counts WHERE profile = ? AND key = 'image'", (P,)).fetchall())
    present = n.get("all", 0) - n.get("missing", 0)
    return {
        "unnamed": c.execute(f"""SELECT COUNT(*) FROM counts k JOIN prompts p ON p.profile = k.profile AND p.hash = k.value
                                 WHERE k.profile = ? AND k.key = 'prompt' AND {labels.PROMPT_NAME} IS NULL""", (P,)).fetchone()[0],
        "aliases": sorted(set(labels.prompt_names(c, P).values()), key=str.lower),
        "counts": {"total": n.get("all", 0), "with_meta": n.get("meta", 0), "missing": n.get("missing", 0), "trash": n.get("trash", 0),
                   "queued": c.execute(f"SELECT COUNT(*) FROM queue WHERE profile = ? AND state = '{JOB.WAITING}'", (P,)).fetchone()[0]},  # the jobs that wait
        "scores": {"done": counts.of(c, "scored", "done", P), "of": present},
    }


def prompt_nav(c, f: ImageFilter, axis: str = "") -> list[dict]:
    """The exact prompts within a filter, for the prompt navigator: image count and, when an axis is
    given (what compare mode compares), how many different values of it each prompt has.
    Prompts that have something to compare come first, then newest first."""
    w, a = f.where()
    cols = [sql for sql in (axis_sql(x) for x in axis.split(",")) if sql]  # several fields: their combinations
    span = (f"COUNT(DISTINCT {cols[0]})" if len(cols) == 1
            else "COUNT(DISTINCT " + " || '|' || ".join(f"coalesce({c}, '')" for c in cols) + ")" if cols else "1")
    rows = c.execute(f"""SELECT prompt_hash h, COUNT(*) n, {span} span, MAX(made_at) last FROM images
                         WHERE {w} AND prompt_hash IS NOT NULL GROUP BY prompt_hash ORDER BY (span >= 2) DESC, last DESC""", a).fetchall()
    pal = db.prompt_aliases(c)
    return [{"hash": r["h"], "count": r["n"], "span": r["span"], "alias": pal.get(r["h"])} for r in rows]
