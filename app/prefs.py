"""Settings changed in the app (the gear, top right), kept in the database; .env only says where things are
(ComfyUI's folder, the data folder, the port, the user). Each one applies at once: code reads them when it
needs them, and a few have a hook to redo something (reconnect to ComfyUI, restart the scorer).
"""
from __future__ import annotations

import json
import re
import threading
from dataclasses import asdict, dataclass
from typing import Any, Callable

from . import db


class PrefError(ValueError):
    pass


@dataclass(frozen=True)
class Pref:
    key: str
    group: str
    label: str
    kind: str          # int | float | bool | text | url | names | cuts | seeds | folder | select | checkpoint | sampler | scheduler
    default: Any
    hint: str = ""
    min: float | None = None
    max: float | None = None
    options: tuple = ()


PREFS = [
    Pref("comfy_url", "ComfyUI", "Address", "url", "http://127.0.0.1:8188", "new tasks, queue, live preview"),
    Pref("auto_scan_minutes", "Scanning", "Scan every", "int", 1, "minutes; 0: only by hand", 0, 1440),
    Pref("auto_move", "Scanning", "Move after each scan", "bool", False),
    Pref("min_age_seconds", "Scanning", "Leave files younger than", "int", 5, "seconds", 0, 3600),
    Pref("exclude_dirs", "Scanning", "Folders to skip", "names", [], "names, comma separated; hidden ones always"),
    Pref("sorted_subdir", "Scanning", "Sorted folder", "folder", "sorted", "in output/; new moves only"),
    Pref("scores", "Scores", "Automatic scores", "bool", True, "in the background, lowest priority"),
    Pref("score_threads", "Scores", "Threads", "int", 4, "never more than the machine has", 1, 64),
    Pref("star_cuts", "Scores", "Star cuts", "cuts", [4.5, 5.2, 5.8, 6.4], "aesthetic score where 2, 3, 4, 5 stars start"),
    Pref("gen_random_count", "New task", "Random seeds", "int", 10, "how many, to start with", 1, 1000),
    Pref("gen_range", "New task", "Seed range", "seeds", "1-100", "to start with"),
    Pref("enhance_model", "Enhance", "Model", "checkpoint", "", "Does every image, whatever made it"),
    Pref("enhance_sampler", "Enhance", "Sampler", "sampler", "dpmpp_2m", "With that model"),
    Pref("enhance_scheduler", "Enhance", "Scheduler", "scheduler", "karras", "With that model"),
    Pref("enhance_steps", "Enhance", "Steps", "int", 25, "With that model", 1, 150),
    Pref("enhance_cfg", "Enhance", "CFG", "float", 5.0, "With that model", 0, 30),
    Pref("face_denoise", "Enhance", "Face denoise", "float", 0.3, "", 0.05, 1),
    Pref("face_add", "Enhance", "Face: add to prompt", "text", "detailed eyes"),
    Pref("textures_denoise", "Enhance", "Textures denoise", "float", 0.35, "", 0.05, 1),
    Pref("textures_scale", "Enhance", "Textures scale", "select", 1.5, "", options=(1.25, 1.5, 2.0)),
    Pref("sidebar_prompts", "Gallery", "Prompts in the sidebar", "int", 10, "before Show all", 3, 100),
    Pref("category_names", "Gallery", "Names per category", "int", 10, "before Show all", 3, 100),
]
BY_KEY = {p.key: p for p in PREFS}
KEY = "pref:"

_cache: dict[str, Any] | None = None
_lock = threading.Lock()
_hooks: dict[str, list[Callable[[Any], None]]] = {}


def _load() -> dict[str, Any]:
    global _cache
    with _lock:
        if _cache is None:
            rows = db.connect().execute("SELECT key, value FROM settings WHERE key LIKE ?", (KEY + "%",)).fetchall()
            stored = {r["key"][len(KEY):]: json.loads(r["value"]) for r in rows}
            _cache = {p.key: stored.get(p.key, p.default) for p in PREFS}
        return _cache


def get(key: str) -> Any:
    return _load()[key]


def sorted_dir(settings) -> "Path":
    """Where the mover sorts to: a folder in the first scanned folder (ComfyUI's output/), so moves are renames."""
    return settings.scan_dirs[0] / get("sorted_subdir")


def forget() -> None:
    """Read them again (another database: tests)."""
    global _cache
    _cache = None


def check(p: Pref, v: Any) -> Any:
    """The value as stored, or PrefError saying what's wrong."""
    try:
        if p.kind == "bool":
            if not isinstance(v, bool):
                raise PrefError("on or off")
            return v
        if p.kind in ("int", "float"):
            if isinstance(v, bool) or v in (None, ""):
                raise PrefError("a number")
            x = float(v)
            if p.kind == "int":
                if not x.is_integer():
                    raise PrefError("a whole number")
                x = int(x)
            if (p.min is not None and x < p.min) or (p.max is not None and x > p.max):
                raise PrefError(f"{p.min:g} to {p.max:g}")
            return x
        if p.kind == "select":
            x = float(v)
            if x not in p.options:
                raise PrefError("one of " + ", ".join(f"{o:g}" for o in p.options))
            return x
        v = v if isinstance(v, list) else str(v).strip()
        if p.kind == "url":
            if not re.fullmatch(r"https?://[^\s/]+(/\S*)?", v):
                raise PrefError("like http://127.0.0.1:8188")
            return v.rstrip("/")
        if p.kind in ("checkpoint", "sampler", "scheduler"):  # one of ComfyUI's (the window lists them); a checkpoint may be none
            if not v and p.kind != "checkpoint":
                raise PrefError("pick one")
            return v
        if p.kind == "folder":
            if not v or v in (".", "..") or re.search(r"[/\\]", v):
                raise PrefError("one folder name")
            return v
        if p.kind == "names":
            names = v if isinstance(v, list) else [x.strip() for x in v.split(",")]
            return [x for x in names if x]
        if p.kind == "cuts":
            cuts = [float(x) for x in (v if isinstance(v, list) else re.split(r"[,\s]+", v)) if str(x).strip()]
            if len(cuts) != 4 or cuts != sorted(set(cuts)):
                raise PrefError("four rising numbers")
            return cuts
        if p.kind == "seeds":
            from .generate import GenError, parse_seed_spec
            try:
                if not parse_seed_spec(v):
                    raise PrefError("some seeds, like 1-100")
            except GenError as e:
                raise PrefError(str(e)) from None
            return v
        if len(v) > 200:
            raise PrefError("at most 200 characters")
        return v
    except (TypeError, ValueError) as e:
        if isinstance(e, PrefError):
            raise
        raise PrefError("a number" if p.kind in ("int", "float", "select", "cuts") else str(e)) from None


def put(key: str, value: Any) -> Any:
    """Store a setting (None: back to the default) and run its hooks. Returns the value now in use."""
    p = BY_KEY.get(key)
    if not p:
        raise PrefError(f"no setting {key}")
    v = p.default if value is None else check(p, value)
    c = db.connect()
    if value is None:
        c.execute("DELETE FROM settings WHERE key=?", (KEY + key,))
    else:
        db.set_setting(c, KEY + key, json.dumps(v))
    c.commit()
    old = _load()[key]
    _load()[key] = v
    if v != old:
        for fn in _hooks.get(key, []):
            fn(v)
    return v


def on(keys: str | tuple[str, ...], fn: Callable[[Any], None]) -> None:
    """Call fn(new value) when one of these settings changes."""
    for k in (keys,) if isinstance(keys, str) else keys:
        _hooks.setdefault(k, []).append(fn)


def listing() -> list[dict]:
    """For the settings window: each setting with its value."""
    vals = _load()
    return [asdict(p) | {"value": vals[p.key], "options": list(p.options)} for p in PREFS]
