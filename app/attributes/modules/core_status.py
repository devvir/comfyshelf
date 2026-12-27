"""What the app knows of an image besides how it was made: when it was made, whether its file says how, whether it
is in the trash, what automatic enhancement decided."""
from __future__ import annotations

from .. import Attribute, Hooks, Module, Param, Show
from ..columns import entries, listed, none_or_any, searched, with_none
from ...states import IMG

S = "system"
AUTO = {"waiting": "waiting", "passed": "would pass", "failed": "below the minimums", "queued": "enhanced", "error": "not queued", "skipped": "skipped"}
AUTO_STATE = "(SELECT state FROM auto WHERE auto.image_id = images.id)"  # automatic enhancement's decision (auto.py)


def _auto_where(attr, f):
    vals, parts, args = none_or_any(f.picked.get(attr.key) or [], *_judged(attr))
    if vals:
        parts.append(f"{AUTO_STATE} IN ({','.join('?' * len(vals))})")
        args += vals
    return (f"({' OR '.join(parts)})", args) if parts else None


def _judged(attr) -> tuple[str, list]:
    return f"{AUTO_STATE} IS NOT NULL", []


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


def shown(extra: dict) -> tuple[bool, bool, bool, str]:
    """Which images the gallery shows, three switches of their own: kept (in the library, not the trash; on unless
    "0"), queued (the jobs waiting for theirs: waiting.py) and trashed; and meta (with metadata, without, or all).
    An older address's meta "trash" is the trash alone."""
    meta = extra.get("meta", "")
    if meta == "trash":
        return False, False, True, ""
    return extra.get("kept", "1") != "0", extra.get("queued", "") == "1", extra.get("trashed", "") == "1", meta


def _meta_where(attr, f):
    """The images of the switches that are on (shown): kept, in the trash, or (asked for) the missing ones; with
    metadata, without, or all. The image being generated (the one kind of row in the queued state: placeholders.py)
    is there with the kept ones or the queued ones. The jobs that wait are not rows of the library: the gallery reads
    them beside its images (waiting.py), and read as images they are in the queued state too."""
    kept, queued, trashed, meta = shown(f.extra)
    if f.missing:
        w, a = ["missing = ?"], [IMG.MISSING]
    else:
        states = [*([IMG.PRESENT] if kept else []), *([IMG.QUEUED] if kept or queued else []), *([IMG.TRASHED] if trashed else [])]
        if not states:
            return "0", []
        w = [f"missing IN ({','.join('?' * len(states))})"]
        a = states
    if meta == "with":
        w.append("has_meta = 1")
    elif meta == "without":
        w.append("has_meta = 0")
    return " AND ".join(w), a


from ..filtering import DEFAULT_KIND  # noqa: E402
KINDS: dict[str, str] = {}  # the kinds of file there are (kinds.py: the core's, and those extensions add), or every kind: as the gallery's switch names them


def _kinds_now() -> None:
    from ... import kinds
    KINDS.clear()
    KINDS.update({**{k.id: k.label for k in kinds.all()}, "all": "All"})


def kinds_shown() -> dict[str, str]:
    return KINDS


def _kind_where(attr, f):
    """One kind of file at a time (images, unless asked): images and videos are seldom looked at together."""
    return None if f.kind == "all" else ("kind = ?", [f.kind])


def _check_kind(v: str) -> None:
    from fastapi import HTTPException
    if v and v not in kinds_shown():
        raise HTTPException(400, f"There is no kind of file named {v}. The kinds are {', '.join(kinds_shown())}.")


def _auto_counts():
    from ...counts import SHOWN, Count
    return (Count("auto", "(SELECT state FROM auto WHERE auto.image_id = I.id)", SHOWN, ("auto",)),)


MODULE = Module("core_status", "Status", builtin=True, required=True, attributes=(
    Attribute("kind", "Type", "choice", S, required=True, options={"choices": KINDS, "default": DEFAULT_KIND}, show=Show(sidebar=1),
              hooks=Hooks(where=_kind_where, picks=False, params=(Param("kind", check=_check_kind),))),
    Attribute("auto", "Auto enhance", "choice", S, fixed=True, options={"choices": AUTO, "none": "not judged"}, show=Show(sidebar=40),
              hooks=Hooks(where=_auto_where, facet=with_none(listed(), _judged, kept=False), values=searched(_auto_values), axis=lambda a: AUTO_STATE,
                          counts=_auto_counts(), tables={"auto": ("I.id = {r}.image_id", ("image_id", "state"))})),
    Attribute("made", "Generated", "date", S, show=Show(sidebar=120, panel=True, sort=10),
              hooks=Hooks(where=_made_where, picks=False, params=(Param("made", check=_check_made, narrows=True),), key=lambda a, f, desc: "made_at")),
    Attribute("meta", "Files", "choice", S, required=True, options={"choices": {"with": "with metadata", "without": "without", "": "all"}, "default": "with"},
              show=Show(sidebar=130), hooks=Hooks(where=_meta_where, picks=False, params=(Param("meta"), Param("kept", "1"), Param("queued"), Param("trashed")))),
))


def _watch_kinds() -> None:
    from ... import kinds, media  # noqa: F401 - media adds the core's own
    kinds.on_change(_kinds_now)


_watch_kinds()
