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
    kind: str          # int | float | bool | text | url | names | cuts | seeds | folder | select (numbers) | choice ((value, label) pairs)
                       # | checkpoint | sampler | scheduler | upscaler | loras | preset (sets the others on its page: PRESETS)
    default: Any
    hint: str = ""
    min: float | None = None
    max: float | None = None
    options: tuple = ()
    section: str = ""
    needs: str = ""    # another setting that must be set for this one to matter (shown disabled until then)


PREFS = [  # group: a page of the settings window; section: a heading on it
    Pref("comfy_url", "ComfyUI", "Address", "url", "http://127.0.0.1:8188"),
    Pref("auto_scan_minutes", "Library", "Scan every", "int", 1, "minutes; 0: only by hand", 0, 1440, section="Scan"),
    Pref("min_age_seconds", "Library", "Leave files younger than", "int", 5, "seconds", 0, 3600, section="Scan"),
    Pref("exclude_dirs", "Library", "Folders to skip", "names", [], "names, comma separated; hidden ones always", section="Scan"),
    Pref("auto_move", "Library", "Move after each scan", "bool", False, section="Move"),
    Pref("sorted_subdir", "Library", "Sorted folder", "folder", "sorted", "in output/; new moves only", section="Move"),
    Pref("sidebar_prompts", "Gallery", "Prompts in the sidebar", "int", 10, "before Show all", 3, 100, section="Sidebar"),
    Pref("category_names", "Gallery", "Names per category", "int", 10, "before Show all", 3, 100, section="Sidebar"),
    Pref("scores", "Gallery", "Automatic scores", "bool", True, section="Scores"),
    Pref("score_threads", "Gallery", "Threads", "int", 4, "", 1, 64, section="Scores"),
    Pref("star_cuts", "Gallery", "Star cuts", "cuts", [4.5, 5.2, 5.8, 6.4], "aesthetic score where 2, 3, 4, 5 stars start", section="Scores"),
    Pref("gen_random_count", "New task", "Random seeds", "int", 10, "how many, to start with", 1, 1000, section="Seeds"),
    Pref("gen_range", "New task", "Seed range", "seeds", "1-100", "to start with", section="Seeds"),
    Pref("enhance_model", "Enhance", "Default", "checkpoint", "", section="Model"),
    Pref("enhance_loras", "Enhance", "LoRAs", "loras", [], section="Sampling", needs="enhance_model"),
    Pref("enhance_sampler", "Enhance", "Sampler", "sampler", "dpmpp_2m", section="Sampling", needs="enhance_model"),
    Pref("enhance_scheduler", "Enhance", "Scheduler", "scheduler", "karras", section="Sampling", needs="enhance_model"),
    Pref("enhance_steps", "Enhance", "Steps", "int", 25, "", 1, 150, section="Sampling", needs="enhance_model"),
    Pref("enhance_cfg", "Enhance", "CFG", "float", 5.0, "", 0, 30, section="Sampling", needs="enhance_model"),
    Pref("face_denoise", "Enhance", "Denoise", "float", 0.3, "", 0.05, 1, section="Face"),
    Pref("face_add", "Enhance", "Add to prompt", "text", "detailed eyes", section="Face"),
    Pref("textures_denoise", "Enhance", "Denoise", "float", 0.35, "", 0.05, 1, section="Textures"),
    Pref("textures_add", "Enhance", "Add to prompt", "text", "", section="Textures"),
    Pref("textures_scale", "Enhance", "Scale", "select", 1.5, "", options=(1.0, 1.25, 1.5, 2.0), section="Textures"),
    # automatic enhancement of good candidates (auto.py): its own settings, starting from Enhance's defaults
    Pref("auto_mode", "Auto enhance", "Mode", "choice", "", options=(("", "Off"), ("dry", "Dry run: mark only"), ("on", "On")), section="When"),
    Pref("auto_source", "Auto enhance", "Images", "choice", "tasks", options=(("tasks", "From New task"), ("all", "Every new image")), section="When"),
    Pref("auto_preset", "Auto enhance", "Preset", "preset", "", options=(("cpu", "CPU only"), ("balanced", "Balanced"), ("gpu_fast", "GPU fast"),
                                                                       ("gpu_quality", "GPU quality (slow)")), section="When"),
    Pref("auto_min_stars", "Auto enhance", "Stars at least", "int", 3, "yours, else predicted; 0: any", 0, 5, section="Quality"),
    Pref("auto_min_aesthetic", "Auto enhance", "Aesthetic at least", "float", 0.0, "0: any", 0, 10, section="Quality"),
    Pref("auto_min_match", "Auto enhance", "Prompt match at least", "float", 0.0, "0: any", 0, 100, section="Quality"),
    Pref("auto_best_n", "Auto enhance", "Best of each batch", "int", 0, "0: all that pass", 0, 1000, section="Quality"),
    Pref("auto_best_pct", "Auto enhance", "Top % of each batch", "int", 0, "0: all that pass", 0, 100, section="Quality"),
    Pref("auto_face", "Auto enhance", "Face", "bool", True, section="Steps"),
    Pref("auto_textures", "Auto enhance", "Textures", "bool", True, section="Steps"),
    Pref("auto_upscale", "Auto enhance", "Upscale", "bool", False, section="Steps"),
    Pref("auto_front", "Auto enhance", "Queue at the top", "bool", False, section="Steps"),
    Pref("auto_model", "Auto enhance", "Model", "checkpoint", "", section="Model"),
    Pref("auto_loras", "Auto enhance", "LoRAs", "loras", [], section="Model", needs="auto_model"),
    Pref("auto_sampler", "Auto enhance", "Sampler", "sampler", "dpmpp_2m", section="Model", needs="auto_model"),
    Pref("auto_scheduler", "Auto enhance", "Scheduler", "scheduler", "karras", section="Model", needs="auto_model"),
    Pref("auto_steps", "Auto enhance", "Steps", "int", 25, "", 1, 150, section="Model", needs="auto_model"),
    Pref("auto_cfg", "Auto enhance", "CFG", "float", 5.0, "", 0, 30, section="Model", needs="auto_model"),
    Pref("auto_face_denoise", "Auto enhance", "Denoise", "float", 0.3, "", 0.05, 1, section="Face", needs="auto_face"),
    Pref("auto_face_add", "Auto enhance", "Add to prompt", "text", "detailed eyes", section="Face", needs="auto_face"),
    Pref("auto_textures_denoise", "Auto enhance", "Denoise", "float", 0.35, "", 0.05, 1, section="Textures", needs="auto_textures"),
    Pref("auto_textures_add", "Auto enhance", "Add to prompt", "text", "", section="Textures", needs="auto_textures"),
    Pref("auto_textures_scale", "Auto enhance", "Scale", "select", 1.5, "", options=(1.0, 1.25, 1.5, 2.0), section="Textures", needs="auto_textures"),
    Pref("auto_upscale_model", "Auto enhance", "Model", "upscaler", "", section="Upscale", needs="auto_upscale"),
    Pref("auto_upscale_scale", "Auto enhance", "Scale", "select", 2.0, "", options=(1.5, 2.0, 3.0, 4.0), section="Upscale", needs="auto_upscale"),
]

# a preset sets every setting it names; the preset shown is the one all of whose values are in use, else none
# (Custom). Upscaler '': the best installed one, '-': a plain resize.
_AUTO = {"auto_min_stars": 3, "auto_min_aesthetic": 0.0, "auto_min_match": 0.0, "auto_best_n": 0, "auto_best_pct": 0,
         "auto_face": True, "auto_textures": True, "auto_upscale": False, "auto_model": "", "auto_loras": [],
         "auto_sampler": "dpmpp_2m", "auto_scheduler": "karras", "auto_steps": 25, "auto_cfg": 5.0,
         "auto_face_denoise": 0.3, "auto_face_add": "detailed eyes", "auto_textures_denoise": 0.35, "auto_textures_add": "",
         "auto_textures_scale": 1.5, "auto_upscale_model": "", "auto_upscale_scale": 2.0}
PRESETS = {"auto_preset": {
    # few images get through, each with the cheapest passes: a face fix and a plain resize
    "cpu": _AUTO | {"auto_best_n": 2, "auto_textures": False, "auto_upscale": True, "auto_upscale_model": "-"},
    "balanced": _AUTO | {"auto_best_n": 3, "auto_textures_scale": 1.25, "auto_textures_denoise": 0.3},
    "gpu_fast": _AUTO,
    "gpu_quality": _AUTO | {"auto_face_denoise": 0.35, "auto_upscale": True},
}}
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
        if p.kind == "preset":
            if v not in PRESETS[p.key]:
                raise PrefError("one of " + ", ".join(label for _, label in p.options))
            return v
        if p.kind == "choice":
            if v not in [o for o, _ in p.options]:
                raise PrefError("one of " + ", ".join(label for _, label in p.options))
            return v
        if p.kind == "select":
            x = float(v)
            if x not in p.options:
                raise PrefError("one of " + ", ".join(f"{o:g}" for o in p.options))
            return x
        if p.kind == "loras":  # [{name, strength}]: names are ComfyUI's (the window lists them)
            if not isinstance(v, list) or not all(isinstance(x, dict) and isinstance(x.get("name"), str) for x in v):
                raise PrefError("a list of LoRAs")
            out = [{"name": x["name"].strip(), "strength": round(float(x.get("strength", 1)), 3)} for x in v if x["name"].strip()]
            if any(not -5 <= x["strength"] <= 5 for x in out):
                raise PrefError("strength -5 to 5")
            return out
        v = v if isinstance(v, list) else str(v).strip()
        if p.kind == "url":
            if not re.fullmatch(r"https?://[^\s/]+(/\S*)?", v):
                raise PrefError("like http://127.0.0.1:8188")
            return v.rstrip("/")
        if p.kind in ("checkpoint", "sampler", "scheduler", "upscaler"):  # one of ComfyUI's (the window lists them); some may be none
            if not v and p.kind not in ("checkpoint", "upscaler"):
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
            cuts = [round(float(x), 2) for x in (v if isinstance(v, list) else re.split(r"[,\s]+", v)) if str(x).strip()]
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
    if p.kind == "preset":  # not kept: it sets the settings it names
        name = check(p, value)
        for k, x in PRESETS[key][name].items():
            put(k, None if x == BY_KEY[k].default else x)
        return name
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


def preset_in_use(key: str) -> str:
    """The preset whose values are all in use, or '' (Custom)."""
    vals = _load()
    return next((name for name, sets in PRESETS[key].items() if all(vals[k] == x for k, x in sets.items())), "")


def listing() -> list[dict]:
    """For the settings window: each setting with its value."""
    vals = _load()
    return [asdict(p) | {"value": preset_in_use(p.key) if p.kind == "preset" else vals[p.key],
                         "options": [list(o) if isinstance(o, tuple) else o for o in p.options]} for p in PREFS]
