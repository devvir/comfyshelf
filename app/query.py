"""What the gallery's filters share (stars as SQL, seed ranges and days parsed) and the shape of a gallery card. The
filter itself is the attributes registry's (app/attributes/filtering.py): each attribute's module has its code."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

from fastapi import HTTPException

from . import anatomy, db, prefs, scores
from .context import rel

# stars: yours, else the ones predicted from the automatic aesthetic score (fixed cut points, a setting, so an
# image's predicted stars never depend on the rest of the library); 0: neither
SCORE = lambda col: f"(SELECT {col} FROM scores WHERE scores.sha256 = images.sha256 AND scores.model = '{scores.MODEL}')"
MINE = "(SELECT value FROM attribute_values WHERE profile = images.profile AND attr = 'stars' AND kind = 'image' AND target = images.sha256)"  # yours, in this space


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

AUTO_STATE = "(SELECT state FROM auto WHERE auto.image_id = images.id)"  # automatic enhancement's decision (auto.py)
SHORT = 8  # a prompt hash as shown and copied: its first characters; every filter takes that form (or the whole)


SEEDS_RE = re.compile(r"\s*\d+\s*(-\s*\d+\s*)?")


def parse_seeds(spec: str) -> list[tuple[int, int]]:
    """'2-8,100,2300-2400' -> [(2, 8), (100, 100), (2300, 2400)]; ValueError if it isn't that."""
    out = []
    for part in filter(str.strip, spec.split(",")):
        if not SEEDS_RE.fullmatch(part):
            raise ValueError(f'"{part.strip()}" is not a seed or a range.')
        lo, _, hi = part.partition("-")
        lo, hi = int(lo), int(hi or lo)
        out.append((min(lo, hi), max(lo, hi)))
    return out


def parse_made(spec: str) -> tuple[float, float] | None:
    """'2026-12-01..2026-12-05' (days, the last included) -> epoch seconds [from, to); '' -> None."""
    if not spec:
        return None
    try:
        lo, hi = spec.split("..")
        day = lambda s, end: (datetime.fromisoformat(s) + timedelta(days=end)).timestamp()
        return day(lo, 0), day(hi, 1)
    except ValueError:
        raise HTTPException(400, "Enter dates as YYYY-MM-DD..YYYY-MM-DD.") from None


# a card needs only these; prompts, the graph and file details load when an image is opened
def card_cols() -> str:
    return ("id, sha256, family, path, width, height, duration, gen_w, gen_h, model, loras_json, seed, steps, cfg, sampler, scheduler, prompt_hash, has_meta, parse_error, trashed, "
            f"coalesce({MINE}, 0) AS stars, {auto_sql()} AS auto, {AUTO_STATE} AS auto_state, {EXTENDED_FROM} AS extended_from, {APPLIED_FROM} AS applied_from, {APPLIED_WITH} AS applied_with, {FILM} AS film" + attribute_cols())


# a video made by extending another: the version before its last extension (an artifact of its job), so its menu
# offers Retry extension and Undo extension without asking when it opens
EXTENDED_FROM = ("(SELECT x.id FROM artifacts x WHERE x.job = images.job AND x.kind = 'extended' "
                 "ORDER BY x.ord DESC, x.id DESC LIMIT 1)")


# a picture a template was applied to (Enhance > Restore photograph): the file it started from (an artifact of its
# job) and the template's menu name, so its menu offers Retry without asking when it opens
APPLIED_FROM = ("(SELECT x.id FROM artifacts x WHERE x.job = images.job AND x.kind = 'original' "
                "AND EXISTS (SELECT 1 FROM submissions sb WHERE sb.prompt_id = images.job AND sb.kind = 'apply') "
                "ORDER BY x.ord, x.id LIMIT 1)")
# the film a video is, or is a scene of (films.py), so its menu opens the script
FILM = ("coalesce((SELECT f.id FROM films f WHERE f.video = images.id), "
        "(SELECT s.film FROM film_scenes s WHERE s.job = images.job))")
APPLIED_WITH = "(SELECT sb.what FROM submissions sb WHERE sb.prompt_id = images.job AND sb.kind IN ('apply', 'extend') LIMIT 1)"


def attribute_cols() -> str:
    """What the attributes read of an image, for a query over images: each one's own columns (its columns hook), and
    the values of those kept in attribute_values."""
    from .attributes import all as every, storage
    return ("".join(", " + a.hooks.columns(a) for a in every() if a.hooks.columns)
            + storage.card_columns([a for a in every() if a.hooks.stored]))


def cards(c):
    """How this request's rows (card_cols) become cards: card(row). What every card looks up (the names of models
    and prompts, the similar prompts) is read once."""
    from . import similar
    al, pal, groups = db.aliases(c), db.prompt_aliases(c), similar.mine(c)
    return lambda r: card(r, al, pal, groups)


def card(r, aliases: dict, prompt_aliases: dict, groups: dict) -> dict:
    from . import attributes
    from . import placeholders
    loras = json.loads(r["loras_json"] or "[]")
    attrs = {a.id: v for a in attributes.all() if a.hooks.read for v in [a.hooks.read(a, r)] if v is not None}
    job = placeholders.job_of(r["sha256"])  # not generated yet: its job's
    return {"attrs": attrs, **({"making": job} if job else {}),
        "id": r["id"], "v": r["sha256"][:12], "extended_from": r["extended_from"], "applied_from": r["applied_from"], "applied_with": r["applied_with"], "film": r["film"], "thumb": "" if job else db.media_url("thumb", r["id"], r["sha256"]),
        "file": "" if job else db.media_url("file", r["id"], r["sha256"]),
        "path": rel(r["path"]), "width": r["width"], "height": r["height"],
        "duration": r["duration"] if "duration" in r.keys() and r["duration"] and r["duration"] > 0 else None, "made_size": [r["gen_w"], r["gen_h"]] if r["gen_w"] and r["gen_h"] else None,
        "model": r["model"], "model_alias": aliases.get(("model", r["model"])) if r["model"] else None,
        "loras": [{"name": l["short"], "alias": aliases.get(("lora", l["short"])), "strength": l.get("strength_model")} for l in loras],
        "seed": r["seed"], "steps": r["steps"], "cfg": r["cfg"], "sampler": r["sampler"], "scheduler": r["scheduler"],
        "prompt_hash": r["prompt_hash"], "prompt_alias": prompt_aliases.get(r["prompt_hash"] or ""),
        "prompt_group": _group(groups.get(r["prompt_hash"] or ""), prompt_aliases),
        "has_meta": r["has_meta"], "parse_error": r["parse_error"], "stars": r["stars"], "auto": r["auto"], "trashed": r["trashed"],
        "auto_state": r["auto_state"] if "auto_state" in r.keys() else None,
        "family": r["family"], "family_label": anatomy.label(r["family"]) if r["family"] else None,
        **_labels(attrs),
    }


def _group(g: tuple[str, int] | None, prompt_aliases: dict) -> dict | None:
    """The similar prompts an image's prompt is shown with (similar.py), when it has any."""
    return {"hash": g[0], "alias": prompt_aliases.get(g[0]), "prompts": g[1]} if g else None


def _labels(attrs: dict) -> dict:
    """An image's collection and tags as fields of their own, beside attrs (what scripts and older pages read)."""
    coll, tags = attrs.get("collection"), attrs.get("tags")
    return ({"collection": coll["value"], "own_collection": coll["own"]} if coll else {}) | ({"tags": tags["value"], "own_tags": tags["own"]} if tags else {})


# the filter, from the attributes registry (built last: the modules read the names above)
from .attributes.filtering import HASH_RE, Filter, axis_sql, dependency, hash_match  # noqa: E402

ImageFilter = Filter
image_filter = dependency()
__all__ = ["HASH_RE", "ImageFilter", "axis_sql", "hash_match", "image_filter"]
