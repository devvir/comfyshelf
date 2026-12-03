"""Values for the sidebar filters, and per-prompt counts for the prompt navigator."""
from __future__ import annotations

from collections import Counter

from . import db, naming, prefs, scores
from .comfymeta import natural
from .query import AXIS, COLUMNS, ImageFilter, axis_sql, predicted

SHORT = {"model": 6, "lora": 6, "sampler": 6, "scheduler": 6, "seed": 6}  # prompts: a setting; steps and cfg: always all
TEXT_CUT, NEG_CUT = 160, 120
KEYS = ["prompt", *COLUMNS, "lora"]
AUTO_LABELS = {"waiting": "waiting", "passed": "would pass (dry run)", "failed": "failed", "queued": "enhanced",
               "error": "couldn't queue", "skipped": "skipped"}


# what the sidebar counts is kept until the library changes (db.changes()): picking a filter, clearing them,
# paging don't count the whole library again
_kept: dict[tuple, tuple[int, object]] = {}


# the tables each count reads
READS = {"prompt": ("images", "prompts"), "model": ("images", "aliases"), "lora": ("images", "aliases"), "stars": ("images", "ratings", "scores"),
         "stars-base": ("images", "scores"),
         "auto": ("images", "auto"), "totals": ("images", "prompts", "scores")}


def kept(c, what: tuple, count):
    n = db.changes(c, *READS.get(what[1] if what[0] == "values" else what[0], ("images",)))
    hit = _kept.get(what)
    if hit and hit[0] == n:
        return hit[1]
    v = count()
    _kept[what] = (n, v)
    return v


def _stars(c, starsby: str) -> Counter:
    """Images per stars (yours, else predicted; or only one of them), without reading every image when you rate
    one: the predicted count of the whole library is kept until images or scores change, and the rated images
    (few) trade their predicted stars for yours."""
    pred = f"coalesce({predicted('s.aesthetic')}, 0)"
    whole = kept(c, ("stars-base", tuple(prefs.get("star_cuts"))), lambda: Counter(dict(c.execute(
        f"""SELECT {pred} v, COUNT(*) FROM images i LEFT JOIN scores s ON s.sha256 = i.sha256 AND s.model = ?
            WHERE i.missing=0 AND i.has_meta=1 GROUP BY v""", (scores.MODEL,)).fetchall())))
    if starsby == "auto":
        return whole
    rated = c.execute(f"""SELECT r.stars mine, {pred} p FROM ratings r JOIN images i ON i.sha256 = r.sha256 AND i.missing=0 AND i.has_meta=1
                          LEFT JOIN scores s ON s.sha256 = i.sha256 AND s.model = ?""", (scores.MODEL,)).fetchall()
    out = Counter({0: sum(whole.values()) - len(rated)}) if starsby == "me" else Counter(whole)
    for r in rated:
        if starsby != "me":
            out[r["p"]] -= 1
        out[r["mine"]] += 1
    return out


def _prompt_item(r, alias=None, exact=False) -> dict:
    d = {"value": r["hash"], "alias": alias, "label": r["hash"][:8], "count": r["n"], "members": 1, "hashes": [r["hash"]],
         "text": (r["text"] or "")[:TEXT_CUT], "negative": (r["negative"] or "")[:NEG_CUT]}
    if exact:
        d["exact"] = True
    return d


def _groups(c, aliases: list[str]) -> dict[str, dict]:
    """Whole alias groups (every prompt with that alias), each with its count and newest prompt's text."""
    out: dict[str, dict] = {}
    for i in range(0, len(aliases), 500):  # SQLite's limit on parameters
        part = aliases[i:i + 500]
        for r in c.execute(f"""SELECT p.alias, p.hash, p.text, p.negative, COUNT(i.id) n FROM prompts p
                               JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0
                               WHERE p.alias IN ({','.join('?' * len(part))}) GROUP BY p.hash ORDER BY MAX(i.made_at) DESC""", part):
            g = out.get(r["alias"])
            if g is None:
                g = out[r["alias"]] = {"value": "alias:" + r["alias"], "alias": r["alias"], "label": r["alias"], "count": 0, "members": 0,
                                       "hashes": [], "text": (r["text"] or "")[:TEXT_CUT], "negative": (r["negative"] or "")[:NEG_CUT]}
            g["count"] += r["n"]
            g["members"] += 1
            g["hashes"].append(r["hash"])
    return out


def _fold(items: list[dict]) -> list[dict]:
    """Aliases by category ("outdoors/park", and "outdoors" itself as its main name): a category with more
    than its main name is one entry, where its newest name was, with its names inside (children, main first)."""
    cats: dict[str, list] = {}
    for o in items:
        if str(o["value"]).startswith("alias:"):
            cats.setdefault(naming.category(o["alias"]), []).append(o)
    out, done = [], set()
    for o in items:
        cat = naming.category(o["alias"]) if str(o["value"]).startswith("alias:") else None
        kids = cats.get(cat) if cat else None
        if not kids or (len(kids) == 1 and kids[0]["alias"] == cat):  # an alias alone: as it is
            out.append(o)
            continue
        if cat in done:
            continue
        done.add(cat)
        out.append({"value": "cat:" + cat, "alias": cat, "label": cat, "category": True,
                    "count": sum(k["count"] for k in kids), "members": sum(k["members"] for k in kids),
                    "text": kids[0]["text"], "negative": kids[0]["negative"],
                    "children": sorted(kids, key=lambda k: (k["alias"] != cat, natural(k["alias"])))})
    return out


def alphabetical(items: list[dict], key: str) -> list[dict]:
    """Values as they're read: by alias (or name), numbers as numbers; numeric filters by value.
    Prompts: named ones first, then the unnamed by their text; "no LoRA" first."""
    if key == "stars":  # best first, not rated last
        return sorted(items, key=lambda o: (o["value"] == 0, -o["value"]))
    if key in ("steps", "cfg", "seed"):
        num = lambda o: float(o["value"]) if isinstance(o["value"], (int, float)) or str(o["value"]).replace(".", "", 1).isdigit() else float("inf")
        return sorted(items, key=num)
    if key == "prompt":
        return sorted(items, key=lambda o: (not o.get("alias"), natural(o.get("alias") or o.get("text") or o["value"])))
    return sorted(items, key=lambda o: (o["value"] != "(none)", natural(str(o.get("label") or o["value"]))))


def all_values(c, key: str, q: str = "", unnamed: bool = False, starsby: str = "") -> list[dict]:
    """Every value of one filter, most recently used first (steps and cfg in value order): what the
    sidebar shows is picked by that; lists are shown alphabetical().
    q searches labels and values; for prompts also hash, alias, positive and negative of every member."""
    al = db.aliases(c)
    ql = q.strip().lower()
    if key == "prompt":
        w, a = "", []
        if ql:
            w = "AND (lower(p.hash) LIKE ? OR lower(coalesce(p.alias,'')) LIKE ? OR lower(coalesce(p.text,'')) LIKE ? OR lower(coalesce(p.negative,'')) LIKE ?)"
            a = [f"%{ql.lstrip('#')}%"] + [f"%{ql}%"] * 3
        if unnamed:
            w += " AND (p.alias IS NULL OR p.alias = '')"
        rows = c.execute(f"""SELECT p.hash, p.alias, p.text, p.negative, COUNT(i.id) n, MAX(i.made_at) last FROM prompts p
                             JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0
                             WHERE 1=1 {w} GROUP BY p.hash ORDER BY last DESC""", a).fetchall()
        groups: dict[str, dict] = {}
        out = []
        for r in rows:  # prompts sharing an alias are one entry
            if not r["alias"]:
                out.append(_prompt_item(r))
                continue
            g = groups.get(r["alias"])
            if g is None:
                g = groups[r["alias"]] = {"value": "alias:" + r["alias"], "alias": r["alias"], "label": r["alias"], "count": 0, "members": 0,
                                          "hashes": [], "text": (r["text"] or "")[:TEXT_CUT], "negative": (r["negative"] or "")[:NEG_CUT]}
                out.append(g)
            g["count"] += r["n"]
            g["members"] += 1
            g["hashes"].append(r["hash"])
        if ql and not unnamed:  # a matching member shows its whole group, with the group's full count: one query for all
            full = _groups(c, [g["alias"] for g in out if g["alias"]])
            out = [full.get(g["alias"], g) if g["alias"] else g for g in out]
        return _fold(out)
    if key == "lora":
        lc: dict[str, list] = {}
        for r in c.execute("SELECT lora_names, MAX(made_at) last, COUNT(*) n FROM images WHERE missing=0 AND has_meta=1 GROUP BY lora_names"):
            for n in [x for x in (r["lora_names"] or "").split("|") if x] or ["(none)"]:
                e = lc.setdefault(n, [0, 0])
                e[0] += r["n"]
                e[1] = max(e[1], r["last"] or 0)
        out = [{"value": k, "count": v[0], "last": v[1], "label": "no LoRA" if k == "(none)" else al.get(("lora", k))} for k, v in lc.items()]
        out.sort(key=lambda x: -(x["last"] or 0))
    elif key == "stars":
        rows = [{"v": v, "n": n} for v, n in _stars(c, starsby).items() if n]
    elif key == "auto":  # the decisions, few, each to its image
        rows = c.execute("""SELECT a.state v, COUNT(*) n, MAX(i.made_at) last FROM auto a JOIN images i ON i.id = a.image_id
                            WHERE i.missing=0 AND i.has_meta=1 GROUP BY a.state ORDER BY last DESC""").fetchall()
    else:  # each read from its own index (db.SCHEMA)
        col = COLUMNS[key]
        order = col if key in ("steps", "cfg") else "n DESC, last DESC" if key == "seed" else "last DESC"  # seeds: the most used
        rows = c.execute(f"""SELECT {col} v, COUNT(*) n, MAX(made_at) last FROM images
                             WHERE missing=0 AND has_meta=1 AND {col} IS NOT NULL GROUP BY {col} ORDER BY {order}""").fetchall()
    if key not in ("prompt", "lora"):
        label = {"model": lambda v: al.get(("model", v)), "stars": lambda v: "★" * v if v else "none", "auto": AUTO_LABELS.get}.get(key, lambda v: None)
        out = [{"value": r["v"], "count": r["n"], "label": label(r["v"])} for r in rows]
    if ql:
        out = [o for o in out if ql in str(o["value"]).lower() or ql in str(o.get("label") or "").lower()]
    return out


def sidebar(c, selected: dict[str, list[str]], starsby: str = "") -> dict:
    """Per filter: the most recent few values (seeds: the most used) plus the selected ones, and totals."""
    out = {}
    cuts = tuple(prefs.get("star_cuts"))
    for key in KEYS:
        everything = kept(c, ("values", key, starsby, cuts), lambda key=key: all_values(c, key, starsby=starsby))
        sel = set(selected.get(key, []))
        lim = prefs.get("sidebar_prompts") if key == "prompt" else SHORT.get(key)
        chosen = lambda o: str(o["value"]) in sel or any(ch["value"] in sel for ch in o.get("children", []))  # a name in a category
        items = everything[:lim] + [o for o in everything[lim:] if chosen(o)] if lim else list(everything)
        if key == "prompt":  # an exact prompt selected inside an alias group gets its own entry
            have = {str(o["value"]) for o in everything}
            for v in sel - have:
                if v.startswith("alias:"):
                    continue
                r = c.execute("""SELECT p.hash, p.alias, p.text, p.negative, COUNT(i.id) n FROM prompts p
                                 JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0 WHERE p.hash = ? GROUP BY p.hash""", (v,)).fetchone()
                if r:
                    items.append(_prompt_item(r, alias=r["alias"], exact=True))
        out[key] = {"items": alphabetical(items, key), "total": len(everything)}  # the recent few, shown A-Z
    out |= kept(c, ("totals",), lambda: totals(c))
    out["scores"] = {**out["scores"], "status": db.get_setting(c, "scores_status") or ""}
    return out


def totals(c) -> dict:
    """The sidebar's other numbers: unnamed prompts, every alias, image counts, how many are scored."""
    return {
        "unnamed": c.execute("""SELECT COUNT(DISTINCT p.hash) FROM prompts p JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0
                                WHERE p.alias IS NULL OR p.alias = ''""").fetchone()[0],
        "aliases": [r[0] for r in c.execute("SELECT DISTINCT alias FROM prompts WHERE alias IS NOT NULL AND alias != '' ORDER BY lower(alias)")],
        "counts": dict(c.execute("SELECT COUNT(*) total, SUM(has_meta) with_meta, SUM(missing) missing FROM images").fetchone()),
        "scores": {"done": c.execute("""SELECT COUNT(*) FROM scores s WHERE s.model = ?
                                        AND EXISTS (SELECT 1 FROM images i WHERE i.sha256 = s.sha256 AND i.missing = 0)""", (scores.MODEL,)).fetchone()[0],
                   "of": c.execute("SELECT COUNT(DISTINCT sha256) FROM images WHERE missing = 0").fetchone()[0]},
    }


def prompt_nav(c, f: ImageFilter, axis: str = "") -> list[dict]:
    """The exact prompts within a filter, for the prompt navigator: image count and, when an axis is
    given (what compare mode compares), how many different values of it each prompt has.
    Prompts that have something to compare come first, then newest first."""
    w, a = f.where()
    cols = [axis_sql(x) for x in axis.split(",") if x in AXIS]  # several fields: their combinations
    span = (f"COUNT(DISTINCT {cols[0]})" if len(cols) == 1
            else "COUNT(DISTINCT " + " || '|' || ".join(f"coalesce({c}, '')" for c in cols) + ")" if cols else "1")
    rows = c.execute(f"""SELECT prompt_hash h, COUNT(*) n, {span} span, MAX(made_at) last FROM images
                         WHERE {w} AND prompt_hash IS NOT NULL GROUP BY prompt_hash ORDER BY (span >= 2) DESC, last DESC""", a).fetchall()
    pal = db.prompt_aliases(c)
    return [{"hash": r["h"], "count": r["n"], "span": r["span"], "alias": pal.get(r["h"])} for r in rows]
