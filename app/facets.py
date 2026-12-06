"""Values for the sidebar filters, and per-prompt counts for the prompt navigator."""
from __future__ import annotations

from collections import Counter

from . import counts, db, naming, prefs, users
from .comfymeta import natural
from .query import AXIS, COLUMNS, ImageFilter, axis_sql

SHORT = {"model": 6, "lora": 6, "sampler": 6, "scheduler": 6, "seed": 6}  # prompts: a setting; steps and cfg: always all
TEXT_CUT, NEG_CUT = 160, 120
KEYS = ["prompt", *COLUMNS, "lora"]
AUTO_LABELS = {"waiting": "waiting", "passed": "would pass (dry run)", "failed": "failed", "queued": "enhanced",
               "error": "couldn't queue", "skipped": "skipped"}


def _stars(c, starsby: str) -> Counter:
    """Images per stars (yours, else predicted; or only one of them), from the kept counts (counts.py):
    predicted from scores counted by hundredths; a rated image trades its predicted stars for yours."""
    cuts = [round(float(x) * 100) for x in prefs.now().gallery.scores.star_cuts]
    star = lambda b: 1 + sum(b >= cut for cut in cuts)
    P = users.profile_id()
    shown, mine = counts.of(c, "image", "shown", P), Counter(counts.of(c, "mine", profile=P))
    if starsby == "me":
        return mine + Counter({0: shown - sum(mine.values())})
    pred = Counter()
    for b, n in counts.of(c, "aes", profile=P).items():
        pred[star(b)] += n
    pred[0] = shown - sum(pred.values())
    if starsby == "auto":
        return pred
    rated = Counter()  # the rated images' predicted stars
    for b, n in counts.of(c, "raes", profile=P).items():
        rated[star(b)] += n
    rated[0] = sum(mine.values()) - sum(rated.values())
    pred.subtract(rated)
    return pred + mine


def _column(c, key: str, limit: int | None = None, values: list[str] | None = None) -> list:
    """A filter's values with their image counts (counts.py): the most recent first (steps and cfg in value
    order, seeds most used first), only the first few, or only these values."""
    col = COLUMNS.get(key, "lora_names")
    order = "value" if key in ("steps", "cfg") else "n DESC, last DESC" if key == "seed" else "last DESC"
    if values is not None:  # as typed in the address: numbers as numbers
        num = lambda v: int(v) if v.lstrip("-").isdigit() else float(v) if v.replace(".", "", 1).lstrip("-").isdigit() else v
        vals = [num(v) for v in values]
        return c.execute(f"SELECT value v, n, last FROM counts WHERE profile = ? AND key = ? AND value IN ({','.join('?' * len(vals))})",
                         [users.profile_id(), col, *vals]).fetchall() if vals else []
    return c.execute(f"SELECT value v, n, last FROM counts WHERE profile = ? AND key = ? ORDER BY {order}" + (" LIMIT ?" if limit else ""),
                     [users.profile_id(), col] + ([limit] if limit else [])).fetchall()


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
        for r in c.execute(f"""SELECT p.alias, p.hash, p.text, p.negative, k.n FROM prompts p
                               JOIN counts k ON k.profile = p.profile AND k.key = 'prompt' AND k.value = p.hash
                               WHERE p.profile = ? AND p.alias IN ({','.join('?' * len(part))}) ORDER BY k.last DESC""", [users.profile_id(), *part]):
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
        rows = c.execute(f"""SELECT p.hash, p.alias, p.text, p.negative, k.n, k.last FROM counts k
                             JOIN prompts p ON p.profile = k.profile AND p.hash = k.value WHERE k.profile = ? AND k.key = 'prompt' {w} ORDER BY k.last DESC""", [users.profile_id(), *a]).fetchall()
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
    if key == "lora":  # counted per combination of LoRAs
        lc: dict[str, list] = {}
        for r in _column(c, "lora"):
            for n in [x for x in r["v"].split("|") if x] or ["(none)"]:
                e = lc.setdefault(n, [0, 0])
                e[0] += r["n"]
                e[1] = max(e[1], r["last"] or 0)
        out = [{"value": k, "count": v[0], "label": "no LoRA" if k == "(none)" else al.get(("lora", k))}
               for k, v in sorted(lc.items(), key=lambda x: -x[1][1])]
    elif key == "stars":
        out = _out(al, key, [{"v": v, "n": n} for v, n in _stars(c, starsby).items() if n])
    elif key == "auto":
        n = counts.of(c, "auto", profile=users.profile_id())
        out = _out(al, key, [{"v": v, "n": n[v]} for v in AUTO_LABELS if n.get(v)])
    else:
        out = _out(al, key, _column(c, key))
    if ql:
        out = [o for o in out if ql in str(o["value"]).lower() or ql in str(o.get("label") or "").lower()]
    return out


def _out(al: dict, key: str, rows) -> list[dict]:
    """Values with their counts (rows of v, n) as entries, labelled."""
    label = {"model": lambda v: al.get(("model", v)), "stars": lambda v: "★" * v if v else "none", "auto": AUTO_LABELS.get}.get(key, lambda v: None)
    return [{"value": r["v"], "count": r["n"], "label": label(r["v"])} for r in rows]


def sidebar(c, selected: dict[str, list[str]], starsby: str = "") -> dict:
    """Per filter: the most recent few values (seeds: the most used) plus the selected ones, and totals."""
    out = {}
    al = db.aliases(c)
    for key in KEYS:
        sel = set(selected.get(key, []))
        lim = 10 if key == "prompt" else SHORT.get(key)
        if key in COLUMNS and lim:  # a column with many values (seeds: one per image): only the few shown are read
            items = _out(al, key, _column(c, key, limit=lim))
            have = {str(o["value"]) for o in items}
            items += _out(al, key, _column(c, key, values=sorted(sel - have)))
            total = c.execute("SELECT COUNT(*) FROM counts WHERE profile = ? AND key = ?", (users.profile_id(), COLUMNS[key])).fetchone()[0]
            out[key] = {"items": alphabetical(items, key), "total": total}
            continue
        everything = all_values(c, key, starsby=starsby)
        chosen = lambda o: str(o["value"]) in sel or any(ch["value"] in sel for ch in o.get("children", []))  # a name in a category
        items = everything[:lim] + [o for o in everything[lim:] if chosen(o)] if lim else list(everything)
        if key == "prompt":  # an exact prompt selected inside an alias group gets its own entry
            have = {str(o["value"]) for o in everything}
            for v in sel - have:
                if v.startswith("alias:"):
                    continue
                r = c.execute("""SELECT p.hash, p.alias, p.text, p.negative, k.n FROM prompts p
                                 JOIN counts k ON k.profile = p.profile AND k.key = 'prompt' AND k.value = p.hash WHERE p.profile = ? AND p.hash = ?""", (users.profile_id(), v)).fetchone()
                if r:
                    items.append(_prompt_item(r, alias=r["alias"], exact=True))
        out[key] = {"items": alphabetical(items, key), "total": len(everything)}  # the recent few, shown A-Z
    out |= totals(c)
    out["scores"] = {**out["scores"], "status": db.get_setting(c, "scores_status") or ""}
    return out


def totals(c) -> dict:
    """The sidebar's other numbers: unnamed prompts, every alias, image counts, how many are scored."""
    P = users.profile_id()
    n = dict(c.execute("SELECT value, n FROM counts WHERE profile = ? AND key = 'image'", (P,)).fetchall())
    present = n.get("all", 0) - n.get("missing", 0)
    return {
        "unnamed": c.execute("""SELECT COUNT(*) FROM counts k JOIN prompts p ON p.profile = k.profile AND p.hash = k.value
                                WHERE k.profile = ? AND k.key = 'prompt' AND (p.alias IS NULL OR p.alias = '')""", (P,)).fetchone()[0],
        "aliases": [r[0] for r in c.execute("SELECT DISTINCT alias FROM prompts WHERE profile = ? AND alias IS NOT NULL AND alias != '' ORDER BY lower(alias)", (P,))],
        "counts": {"total": n.get("all", 0), "with_meta": n.get("meta", 0), "missing": n.get("missing", 0), "trash": n.get("trash", 0)},
        "scores": {"done": counts.of(c, "scored", "done", P), "of": present},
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
