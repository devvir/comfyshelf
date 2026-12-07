"""The prompt attribute's values: exact prompts, the names several share (alias:<name>), and the categories of names
(cat:<category>). Part of core_generation (a helper, not a module: its name starts with _)."""
from __future__ import annotations

from ... import labels, naming, users
from ...comfymeta import natural
from ..filtering import hash_match

TEXT_CUT, NEG_CUT = 160, 120


def where(attr, f):
    pv = f.picked.get(attr.key) or []
    if not pv:
        return None
    hashes = [v for v in pv if not v.startswith(("alias:", "cat:"))]
    names = [v[6:] for v in pv if v.startswith("alias:")]
    cats = [v[4:] for v in pv if v.startswith("cat:")]
    parts, a = [], []
    for cat in cats:  # its main name and "cat/...": ranges on the alias index ("0" sorts right after "/")
        parts.append(f"prompt_hash IN ({labels.named()} AND (v.value = ? OR (v.value >= ? || '/' AND v.value < ? || '0')))")
        a += [users.profile_id(), cat, cat, cat]
    if hashes:
        hw, ha = hash_match("prompt_hash", hashes)
        parts.append(hw)
        a += ha
    if names:
        parts.append(f"prompt_hash IN ({labels.named()} AND v.value IN ({','.join('?' * len(names))}))")
        a += [users.profile_id(), *names]
    return "(" + " OR ".join(parts) + ")", a


def item(r, alias=None, exact=False) -> dict:
    d = {"value": r["hash"], "alias": alias, "label": r["hash"][:8], "count": r["n"], "members": 1, "hashes": [r["hash"]],
         "text": (r["text"] or "")[:TEXT_CUT], "negative": (r["negative"] or "")[:NEG_CUT]}
    if exact:
        d["exact"] = True
    return d


def _group(r) -> dict:
    return {"value": "alias:" + r["alias"], "alias": r["alias"], "label": r["alias"], "count": 0, "members": 0,
            "hashes": [], "text": (r["text"] or "")[:TEXT_CUT], "negative": (r["negative"] or "")[:NEG_CUT]}


def groups(c, aliases: list[str]) -> dict[str, dict]:
    """Whole alias groups (every prompt with that alias), each with its count and newest prompt's text."""
    out: dict[str, dict] = {}
    for i in range(0, len(aliases), 500):  # SQLite's limit on parameters
        part = aliases[i:i + 500]
        for r in c.execute(f"""SELECT v.value AS alias, p.hash, p.text, p.negative, k.n FROM attribute_values v
                               JOIN prompts p ON p.profile = v.profile AND p.hash = v.target
                               JOIN counts k ON k.profile = p.profile AND k.key = 'prompt' AND k.value = p.hash
                               WHERE v.profile = ? AND v.attr = 'collection' AND v.kind = 'prompt' AND v.value IN ({','.join('?' * len(part))})
                               ORDER BY k.last DESC""", [users.profile_id(), *part]):
            g = out.get(r["alias"])
            if g is None:
                g = out[r["alias"]] = _group(r)
            g["count"] += r["n"]
            g["members"] += 1
            g["hashes"].append(r["hash"])
    return out


def fold(items: list[dict]) -> list[dict]:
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


def values(attr, c, q: str = "", unnamed: bool = False, extra: dict | None = None) -> list[dict]:
    """Every prompt, most recently used first; q searches hash, alias, positive and negative of every member."""
    ql = q.strip().lower()
    w, a = "", []
    if ql:
        w = "AND (lower(p.hash) LIKE ? OR lower(coalesce(name,'')) LIKE ? OR lower(coalesce(p.text,'')) LIKE ? OR lower(coalesce(p.negative,'')) LIKE ?)"
        a = [f"%{ql.lstrip('#')}%"] + [f"%{ql}%"] * 3
    if unnamed:
        w += " AND name IS NULL"
    rows = c.execute(f"""SELECT p.hash, {labels.PROMPT_NAME} AS name, p.text, p.negative, k.n, k.last FROM counts k
                         JOIN prompts p ON p.profile = k.profile AND p.hash = k.value WHERE k.profile = ? AND k.key = 'prompt' {w} ORDER BY k.last DESC""", [users.profile_id(), *a]).fetchall()
    found: dict[str, dict] = {}
    out = []
    for r in rows:  # prompts sharing an alias are one entry
        if not r["name"]:
            out.append(item(r))
            continue
        g = found.get(r["name"])
        if g is None:
            g = found[r["name"]] = _group({**dict(r), "alias": r["name"]})
            out.append(g)
        g["count"] += r["n"]
        g["members"] += 1
        g["hashes"].append(r["hash"])
    if ql and not unnamed:  # a matching member shows its whole group, with the group's full count: one query for all
        full = groups(c, [g["alias"] for g in out if g["alias"]])
        out = [full.get(g["alias"], g) if g["alias"] else g for g in out]
    return fold(out)


def facet(attr, c, picked: set[str], f) -> dict:
    """The ten most recent, the picked ones, and an exact prompt picked inside a name: its own entry."""
    everything = values(attr, c)
    chosen = lambda o: str(o["value"]) in picked or any(ch["value"] in picked for ch in o.get("children", []))
    items = everything[:10] + [o for o in everything[10:] if chosen(o)]
    have = {str(o["value"]) for o in everything}
    for v in picked - have:
        if v.startswith("alias:"):
            continue
        r = c.execute(f"""SELECT p.hash, {labels.PROMPT_NAME} AS alias, p.text, p.negative, k.n FROM prompts p
                         JOIN counts k ON k.profile = p.profile AND k.key = 'prompt' AND k.value = p.hash WHERE p.profile = ? AND p.hash = ?""", (users.profile_id(), v)).fetchone()
        if r:
            items.append(item(r, alias=r["alias"], exact=True))
    return {"items": attr.hooks.sort(items), "total": len(everything)}
