"""What the app knows of an image besides how it was made: when it was made, whether its file says how, whether it
is in the trash, what automatic enhancement decided."""
from __future__ import annotations

from .. import Attribute, Hooks, Module, Param, Show
from ..columns import entries, listed, searched

S = "system"
AUTO = {"waiting": "waiting", "passed": "would pass (dry run)", "failed": "failed", "queued": "enhanced", "error": "couldn't queue", "skipped": "skipped"}
AUTO_STATE = "(SELECT state FROM auto WHERE auto.image_id = images.id)"  # automatic enhancement's decision (auto.py)


def _auto_where(attr, f):
    vals = f.picked.get(attr.key) or []
    return (f"{AUTO_STATE} IN ({','.join('?' * len(vals))})", list(vals)) if vals else None


def _auto_values(attr, c, extra):
    from ... import counts, users
    n = counts.of(c, "auto", profile=users.profile_id())
    return entries([{"v": v, "n": n[v]} for v in AUTO if n.get(v)], AUTO.get)


def _made_where(attr, f):
    from ...query import parse_made
    span = parse_made(f.extra.get("made", ""))
    return ("made_at >= ? AND made_at < ?", list(span)) if span else None


def _check_made(spec: str) -> None:
    from ...query import parse_made
    parse_made(spec)


def _meta_where(attr, f):
    """Present images (or, asked for, the missing ones), or those in the trash; with metadata, without, or all."""
    meta = f.extra.get("meta", "")
    w, a = ["missing = ?"], [2 if meta == "trash" else 1 if f.missing else 0]
    if meta == "with":
        w.append("has_meta = 1")
    elif meta == "without":
        w.append("has_meta = 0")
    return " AND ".join(w), a


def _auto_counts():
    from ...counts import SHOWN, Count
    return (Count("auto", "(SELECT state FROM auto WHERE auto.image_id = I.id)", SHOWN, ("auto",)),)


MODULE = Module("core_status", "Status", builtin=True, required=True, attributes=(
    Attribute("auto", "Auto enhance", "choice", S, fixed=True, options={"choices": AUTO}, show=Show(sidebar=40),
              hooks=Hooks(where=_auto_where, facet=listed(), values=searched(_auto_values), axis=lambda a: AUTO_STATE,
                          counts=_auto_counts(), tables={"auto": ("I.id = {r}.image_id", ("image_id", "state"))})),
    Attribute("made", "Generated", "date", S, show=Show(sidebar=120, panel=True),
              hooks=Hooks(where=_made_where, picks=False, params=(Param("made", check=_check_made, narrows=True),), order=lambda a, f: "made_at DESC, id DESC")),
    Attribute("meta", "Images", "choice", S, required=True, options={"choices": {"with": "with metadata", "without": "without", "": "all", "trash": "trash"}, "default": "with"},
              show=Show(sidebar=130), hooks=Hooks(where=_meta_where, picks=False, params=(Param("meta"),))),
))
