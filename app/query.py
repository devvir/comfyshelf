"""The gallery's filters as SQL, and the shape of a gallery card."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from fastapi import HTTPException, Query

from . import anatomy, db, labels, prefs, scores, users
from .context import rel

# stars: yours, else the ones predicted from the automatic aesthetic score (fixed cut points, a setting, so an
# image's predicted stars never depend on the rest of the library); 0: neither
SCORE = lambda col: f"(SELECT {col} FROM scores WHERE scores.sha256 = images.sha256 AND scores.model = '{scores.MODEL}')"
MINE = "(SELECT stars FROM ratings WHERE ratings.sha256 = images.sha256)"


def predicted(aesthetic: str) -> str:
    """Stars from an aesthetic score (the star cuts), NULL without one."""
    return (f"CASE WHEN {aesthetic} IS NULL THEN NULL "
            + " ".join(f"WHEN {aesthetic} < {float(cut)} THEN {k + 1}" for k, cut in enumerate(prefs.now().gallery.scores.star_cuts)) + " ELSE 5 END")


def auto_sql() -> str:
    return f"(SELECT {predicted('aesthetic')} FROM scores WHERE scores.sha256 = images.sha256 AND scores.model = '{scores.MODEL}')"


def stars_case(by: str, mine: str, auto: str) -> str:
    """"": yours, else predicted; "me": only yours; "auto": only predicted (mine, auto: the SQL for each)."""
    return {"me": f"coalesce({mine}, 0)", "auto": f"coalesce({auto}, 0)"}.get(by, f"coalesce({mine}, {auto}, 0)")


def stars_sql(by: str = "") -> str:
    """The stars of the image in a query over images (looked up per row)."""
    return stars_case(by, MINE, auto_sql())

# filter param -> images column (prompt and lora have their own rules below)
AUTO_STATE = "(SELECT state FROM auto WHERE auto.image_id = images.id)"  # automatic enhancement's decision (auto.py)
COLUMNS = {"model": "model", "steps": "steps", "cfg": "cfg", "seed": "seed", "sampler": "sampler", "scheduler": "scheduler", "stars": None,  # stars: stars_sql()
           "auto": AUTO_STATE}
# what a compare axis counts, per dimension
AXIS = {**COLUMNS, "lora": "coalesce(lora_names, '')", "prompt": "prompt_hash",
        "dims": "coalesce(width, 0) || 'x' || coalesce(height, 0)", "lora_strength": "coalesce(loras_json, '')"}


def axis_sql(key: str) -> str:
    return stars_sql() if key == "stars" else AXIS[key]
HASH_RE = re.compile(r"#?([0-9a-f]{6,64})", re.I)
SHORT = 8  # a prompt hash as shown and copied: its first characters; every filter takes that form (or the whole)


def hash_match(column: str, hashes: list[str]) -> tuple[str, list]:
    """SQL for rows whose hash is one of these, each given whole or as its start (the short form)."""
    parts, args = [], []
    for h in hashes:
        h = h.lstrip("#").lower()
        if len(h) >= 64:
            parts.append(f"{column} = ?"); args.append(h)
        else:
            parts.append(f"{column} LIKE ?"); args.append(h + "%")
    return "(" + " OR ".join(parts) + ")" if parts else "0", args
ORDER = {"new": "made_at DESC, id DESC", "old": "made_at ASC, id ASC", "seed": "seed, made_at", "cfg": "cfg, made_at", "steps": "steps, made_at"}


@dataclass
class ImageFilter:
    """Everything that narrows the image list: the sidebar's values, the search box, the exact prompt (focus)."""
    values: dict[str, list[str]] = field(default_factory=dict)
    q: str = ""
    meta: str = ""          # "with" | "without" | "" (all) | "trash" (deleted images, in the trash)
    made: tuple[float, float] | None = None  # made between these times (epoch seconds; the end excluded)
    missing: bool = False
    focus: str = ""         # one exact prompt hash
    starsby: str = ""       # stars: "" yours else predicted, "me" only yours, "auto" only predicted
    seeds: list = field(default_factory=list)  # typed seeds: (from, to) ranges, besides the picked ones
    tags: list = field(default_factory=list)   # images with these tags (their own, else their prompt's: labels.py)
    tagmode: str = "all"                       # all of them, or any
    colls: list = field(default_factory=list)  # in these collections (or below them)

    def column(self, key: str) -> str:
        return stars_sql(self.starsby) if key == "stars" else COLUMNS[key]

    def order(self, sort: str) -> str:
        return f"{self.column('stars')} DESC, made_at DESC, id DESC" if sort == "stars" else ORDER.get(sort, ORDER["new"])

    def stars_where(self, vals: list[int]) -> tuple[str, list]:
        """Images with these stars, as sets of hashes (each subquery read once) rather than looked up row by row."""
        cuts = [float(x) for x in prefs.now().gallery.scores.star_cuts]
        bounds = lambda k: (cuts[k - 2] if k >= 2 else None, cuts[k - 1] if k <= len(cuts) else None)  # predicted k: aesthetic in [lo, hi)
        rated = "sha256 IN (SELECT sha256 FROM ratings)"
        scored = f"sha256 IN (SELECT sha256 FROM scores WHERE model = '{scores.MODEL}' AND aesthetic IS NOT NULL)"
        mine = [k for k in vals if k] if self.starsby != "auto" else []
        parts, a = [], []
        if mine:
            parts.append(f"sha256 IN (SELECT sha256 FROM ratings WHERE stars IN ({','.join('?' * len(mine))}))")
            a += mine
        if self.starsby != "me":
            ranges = []
            for k in (k for k in vals if k):
                lo, hi = bounds(k)
                ranges.append(" AND ".join(x for x in ("aesthetic IS NOT NULL", lo is not None and f"aesthetic >= {lo}", hi is not None and f"aesthetic < {hi}") if x))
            if ranges:
                pred = f"sha256 IN (SELECT sha256 FROM scores WHERE model = '{scores.MODEL}' AND (" + " OR ".join(f"({r})" for r in ranges) + "))"
                parts.append(pred if self.starsby == "auto" else f"(NOT {rated} AND {pred})")
        if 0 in vals:  # none: neither yours nor predicted (or only the one counted)
            parts.append({"me": f"NOT {rated}", "auto": f"NOT {scored}"}.get(self.starsby, f"(NOT {rated} AND NOT {scored})"))
        return "(" + " OR ".join(parts) + ")", a

    def where(self) -> tuple[str, list]:
        w, a = ["profile = ?", "missing = ?"], [users.profile_id(), 2 if self.meta == "trash" else 1 if self.missing else 0]  # the request's space
        stars = [int(v) for v in self.values.get("stars") or []]
        if stars:
            sw, sa = self.stars_where(stars)
            w.append(sw)
            a += sa
        for key in COLUMNS:
            if key == "stars":
                continue
            vals, col = self.values.get(key) or [], self.column(key)
            ranges = self.seeds if key == "seed" else []
            if vals or ranges:  # picked values or typed ranges: any of them
                conv = int if key in ("steps", "seed", "stars") else float if key == "cfg" else str
                parts = [f"{col} IN ({','.join('?' * len(vals))})"] if vals else []
                parts += [f"{col} BETWEEN ? AND ?"] * len(ranges)
                w.append("(" + " OR ".join(parts) + ")")
                a += [conv(v) for v in vals] + [n for r in ranges for n in r]
        pv = self.values.get("prompt") or []
        if pv:  # exact hashes, "alias:<name>" for every prompt with that alias, "cat:<category>" for every alias in it
            hashes = [v for v in pv if not v.startswith(("alias:", "cat:"))]
            names = [v[6:] for v in pv if v.startswith("alias:")]
            cats = [v[4:] for v in pv if v.startswith("cat:")]
            parts = []
            for cat in cats:  # its main name and "cat/...": ranges on the alias index ("0" sorts right after "/")
                parts.append("prompt_hash IN (SELECT hash FROM prompts WHERE profile = ? AND (alias = ? OR (alias >= ? || '/' AND alias < ? || '0')))")
                a += [users.profile_id(), cat, cat, cat]
            if hashes:
                hw, ha = hash_match("prompt_hash", hashes)
                parts.append(hw)
                a += ha
            if names:
                parts.append(f"prompt_hash IN (SELECT hash FROM prompts WHERE profile = ? AND alias IN ({','.join('?' * len(names))}))")
                a += [users.profile_id(), *names]
            w.append("(" + " OR ".join(parts) + ")")
        for l in self.values.get("lora") or []:
            if l == "(none)":
                w.append("(lora_names = '' OR lora_names IS NULL)")
            else:
                w.append("lora_names LIKE ?")
                a.append(f"%|{l}|%")
        q = self.q.strip()
        if q:
            m = HASH_RE.fullmatch(q)
            if m:  # a prompt hash (or its start) typed in the search box
                w.append("prompt_hash LIKE ?")
                a.append(m.group(1).lower() + "%")
            else:
                w.append("(positive LIKE ? OR negative LIKE ? OR path LIKE ?)")
                a += [f"%{q}%"] * 3
        if self.tags:
            have = f"(SELECT COUNT(DISTINCT lower(j.value)) FROM json_each({labels.EFF_TAGS}) j WHERE lower(j.value) IN ({','.join('?' * len(self.tags))}))"
            a += [t.lower() for t in self.tags]
            if self.tagmode == "any":
                w.append(f"{have} >= 1")
            else:
                w.append(f"{have} >= ?")
                a.append(len({t.lower() for t in self.tags}))
        if self.colls:
            w.append("(" + " OR ".join(f"({labels.EFF_COLL} = ? OR {labels.EFF_COLL} LIKE ? || '/%')" for _ in self.colls) + ")")
            for col in self.colls:
                a += [col, col]
        if self.focus:
            hw, ha = hash_match("prompt_hash", [self.focus])
            w.append(hw)
            a += ha
        if self.meta == "with":
            w.append("has_meta = 1")
        elif self.meta == "without":
            w.append("has_meta = 0")
        if self.made:
            w.append("made_at >= ? AND made_at < ?")
            a += list(self.made)
        return " AND ".join(w), a


SEEDS_RE = re.compile(r"\s*\d+\s*(-\s*\d+\s*)?")


def parse_seeds(spec: str) -> list[tuple[int, int]]:
    """'2-8,100,2300-2400' -> [(2, 8), (100, 100), (2300, 2400)]; ValueError if it isn't that."""
    out = []
    for part in filter(str.strip, spec.split(",")):
        if not SEEDS_RE.fullmatch(part):
            raise ValueError(f"not a seed or a range: {part.strip()!r}")
        lo, _, hi = part.partition("-")
        lo, hi = int(lo), int(hi or lo)
        out.append((min(lo, hi), max(lo, hi)))
    return out


def image_filter(model: list[str] = Query(None), lora: list[str] = Query(None), prompt: list[str] = Query(None),
                 steps: list[str] = Query(None), cfg: list[str] = Query(None), seed: list[str] = Query(None),
                 sampler: list[str] = Query(None), scheduler: list[str] = Query(None), stars: list[str] = Query(None),
                 auto: list[str] = Query(None), q: str = "", meta: str = "", missing: bool = False, focus: str = "", starsby: str = "", seeds: str = "", made: str = "",
                 tag: list[str] = Query(None), tagmode: str = "all", coll: list[str] = Query(None)) -> ImageFilter:
    """FastAPI dependency: the filter from the query string."""
    vals = {"model": model, "lora": lora, "prompt": prompt, "steps": steps, "cfg": cfg, "seed": seed, "sampler": sampler, "scheduler": scheduler, "stars": stars,
            "auto": auto}
    try:
        ranges = parse_seeds(seeds)
    except ValueError as e:
        raise HTTPException(400, f"seeds: {e}")
    return ImageFilter({k: v for k, v in vals.items() if v}, q, meta, parse_made(made), missing, focus, starsby, ranges, tag or [], tagmode, coll or [])


def parse_made(spec: str) -> tuple[float, float] | None:
    """'2026-12-01..2026-12-05' (days, the last included) -> epoch seconds [from, to); '' -> None."""
    if not spec:
        return None
    try:
        lo, hi = spec.split("..")
        day = lambda s, end: (datetime.fromisoformat(s) + timedelta(days=end)).timestamp()
        return day(lo, 0), day(hi, 1)
    except ValueError:
        raise HTTPException(400, "made: YYYY-MM-DD..YYYY-MM-DD") from None


# a card needs only these; prompts, the graph and file details load when an image is opened
def card_cols() -> str:
    return ("id, sha256, family, path, width, height, model, loras_json, seed, steps, cfg, sampler, scheduler, prompt_hash, has_meta, parse_error, trashed, "
            f"coalesce({MINE}, 0) AS stars, {auto_sql()} AS auto, {AUTO_STATE} AS auto_state, "
            f"{labels.EFF_COLL} AS collection, {labels.EFF_TAGS} AS tags, "
            f"({labels.OWN_COLL} IS NOT NULL) AS own_collection, ({labels.OWN_TAGS} IS NOT NULL) AS own_tags")


def card(r, aliases: dict, prompt_aliases: dict) -> dict:
    loras = json.loads(r["loras_json"] or "[]")
    return {
        "id": r["id"], "v": r["sha256"][:12], "thumb": db.media_url("thumb", r["id"], r["sha256"]), "file": db.media_url("file", r["id"], r["sha256"]),
        "path": rel(r["path"]), "width": r["width"], "height": r["height"],
        "model": r["model"], "model_alias": aliases.get(("model", r["model"])) if r["model"] else None,
        "loras": [{"name": l["short"], "alias": aliases.get(("lora", l["short"])), "strength": l.get("strength_model")} for l in loras],
        "seed": r["seed"], "steps": r["steps"], "cfg": r["cfg"], "sampler": r["sampler"], "scheduler": r["scheduler"],
        "prompt_hash": r["prompt_hash"], "prompt_alias": prompt_aliases.get(r["prompt_hash"] or ""),
        "has_meta": r["has_meta"], "parse_error": r["parse_error"], "stars": r["stars"], "auto": r["auto"], "trashed": r["trashed"],
        "auto_state": r["auto_state"] if "auto_state" in r.keys() else None,
        "family": r["family"], "family_label": anatomy.label(r["family"]) if r["family"] else None,
        **({"collection": r["collection"], "tags": json.loads(r["tags"] or "[]"), "own_collection": bool(r["own_collection"]),
            "own_tags": bool(r["own_tags"])} if "collection" in r.keys() else {}),
    }
