"""Settings changed in the app (the gear, top right), kept in the database; .env only says where things are
(ComfyUI's folder, the data folder, the port, the user). Each one applies at once: code reads them when it
needs them (now().auto.face.denoise), and a few have a hook to redo something (reconnect, restart the scorer).

The models below are the settings: a page of the window per Page, a heading per Section, a row per field.
Each field's type checks a value; S() adds how the window shows it. The window's listing, the defaults, the
presets and the checks all come from here. A setting is named by its path: page.section.field.
"""
from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path
from typing import Annotated, Any, Callable, Literal

from annotated_types import Ge, Le
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, Strict, ValidationError
from pydantic_core import PydanticCustomError

from . import db


class PrefError(ValueError):
    pass


def _bad(msg: str):
    raise PydanticCustomError("pref", msg)


def S(default: Any, label: str, kind: str, hint: str = "", options: tuple = (), needs: str = "", ask: str = "", **constraints) -> Any:
    """A setting: its default, its row in the window (label, kind: which field, hint, options) and another
    setting of its page that must be set for this one to matter (needs, as section.field, or .field in the same section). ask: what turning it on
    does that deserves a yes first (a download, say): the page asks with these words."""
    return Field(default, title=label, description=hint,
                 json_schema_extra={"kind": kind, "options": [list(o) if isinstance(o, tuple) else o for o in options], "needs": needs, "ask": ask},
                 **constraints)


# ---------------------------------------------------------------- value types: what each kind accepts
def _url(v: str) -> str:
    v = v.strip()
    if not re.fullmatch(r"https?://[^\s/]+(/\S*)?", v):
        _bad("like http://127.0.0.1:8188")
    return v.rstrip("/")


def _folder(v: str) -> str:
    v = v.strip()
    if not v or v in (".", "..") or re.search(r"[/\\]", v):
        _bad("one folder name")
    return v


def _host_folder(v: str) -> str:
    v = v.strip()
    v = v.rstrip("/") if len(v) > 1 else v
    if v and (not v.startswith("/") or v == "/" or "\n" in v):
        _bad("a folder on this machine, like /mnt/archive/models")
    return v


def _names(v: Any) -> list:
    return [x.strip() for x in (v if isinstance(v, list) else str(v).split(",")) if str(x).strip()]


def _cuts(v: Any) -> list:
    try:
        cuts = [round(float(x), 2) for x in (v if isinstance(v, list) else re.split(r"[,\s]+", str(v))) if str(x).strip()]
    except (TypeError, ValueError):
        _bad("four rising numbers")
    if len(cuts) != 4 or cuts != sorted(set(cuts)):  # by hundredths: counts.py counts scores so
        _bad("four rising numbers")
    return cuts


def _seeds(v: str) -> str:
    from .generate import GenError, parse_seed_spec
    try:
        if not parse_seed_spec(v):
            _bad("some seeds, like 1-100")
    except GenError as e:
        _bad(str(e))
    return v.strip()


def _picked(v: str) -> str:
    if not v.strip():
        _bad("pick one")
    return v.strip()


def _loras(v: list) -> list:
    return [x for x in v if x.name]


class Lora(BaseModel):
    name: Annotated[str, AfterValidator(str.strip)]  # ComfyUI's (the window lists them)
    strength: Annotated[float, AfterValidator(lambda x: round(x, 3)), Ge(-5), Le(5)] = 1.0


Bool = Annotated[bool, Strict()]  # on or off, not "yes"
Url = Annotated[str, AfterValidator(_url)]
Folder = Annotated[str, AfterValidator(_folder)]
Names = Annotated[list[str], BeforeValidator(_names)]
Cuts = Annotated[list[float], BeforeValidator(_cuts)]
Seeds = Annotated[str, AfterValidator(_seeds)]
Picked = Annotated[str, AfterValidator(_picked)]  # one of ComfyUI's, never none
Text = Annotated[str, AfterValidator(str.strip), Field(max_length=200)]
HostFolder = Annotated[str, AfterValidator(_host_folder), Field(max_length=500)]  # a folder of the machine ComfyShelf runs on
Loras = Annotated[list[Lora], AfterValidator(_loras)]


class Section(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Page(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


def page(title: str, icon: str, place: str = "settings") -> ConfigDict:
    """A page's title and icon, and where it shows: the settings window (taste, whatever you have), or a tool
    (place="tools": choices about your things, like which models enhancing uses)."""
    return ConfigDict(frozen=True, extra="forbid", title=title, json_schema_extra={"icon": icon, "place": place})


def section(cls: type[Section], title: str) -> Any:
    return Field(default_factory=cls, title=title)


# ---------------------------------------------------------------- the settings
class Server(Section):
    url: Url = S(os.environ.get("COMFY_URL", "http://127.0.0.1:8188"), "Address", "url")  # Docker: the stack's engine


def _sources(v: Any) -> list:
    from . import sources
    return [x for x in _names(v) if x in sources.BY_ID]


def _source_options() -> tuple:
    from . import sources
    return tuple((s.id, s.label) for s in sources.ALL)


def _source_defaults() -> list:
    from . import sources
    return [s.id for s in sources.ALL if s.default]


Sources = Annotated[list[str], BeforeValidator(_sources)]


class Tokens(Section):  # finding models, and downloads that need an account
    sources: Sources = S(_source_defaults(), "Search models in", "checks", options=_source_options())
    huggingface: Text = S("", "Hugging Face token", "secret", "For gated models")
    civitai: Text = S("", "Civitai API key", "secret", ".com and .red")


class Explore(Section):  # the Explorer (app/explore)
    adult: Bool = S(False, "Adult content", "bool", "NSFW switch in Explore")


class Cards(Section):  # a machine with several cards: which waiting job a free card takes (app/dispatch.py, app/engines.py)
    affinity: Bool = S(True, "Prefer the loaded model", "bool", "a card takes a job it has the model for")
    window: int = S(20, "Look ahead", "int", "jobs", ge=1, le=500)
    max_skips: int = S(10, "Passed over at most", "int", "times", ge=0, le=1000)
    fails: int = S(3, "Set a card aside after", "int", "failures in a row", ge=1, le=100)
    aside: int = S(60, "Try the card again after", "int", "seconds", ge=1, le=86400)
    speed: Bool = S(False, "Every card on one job", "bool", "experimental")
    speed_after: int = S(20, "Only for jobs longer than", "int", "seconds", ge=0, le=86400)


SIDE_COUNTS = ("auto", *(str(n) for n in range(17)))  # Auto, or a number for every card (0: off)


class Side(Section):  # small engines beside each card's, for quick jobs that must not wait in line (app/side.py)
    per_card: Literal[SIDE_COUNTS] = S("auto", "Side engines per card", "choice", "for Counts",
                                       options=(("auto", "Auto"), ("0", "Off"), *((str(n), str(n)) for n in range(1, 17))))
    reserve: int = S(0, "Card for Inspect", "int", "card number, 0 = none", ge=0, le=16)
    per_job: int = S(1, "Images per Inspect job", "int", "images", ge=1, le=64)


ROLES = (("main", "Main"), ("archive", "Archive"), ("backup", "Backup"))


class BuiltinFolder(Section):  # the models folder in ComfyShelf's own folder: a main one, out of the box (app/folders.py)
    max_gb: int = S(0, "Max size", "int", "GB, 0 = no limit", ge=0, le=1_000_000)


class ExtraFolder(Section):  # model folder 2 or 3: elsewhere (another drive), with a role (app/folders.py)
    folder: HostFolder = S("", "Folder", "text", "empty = off")
    role: Literal["main", "archive", "backup"] = S("main", "Role", "choice", options=ROLES, needs=".folder")
    max_gb: int = S(0, "Max size", "int", "GB, 0 = no limit", ge=0, le=1_000_000, needs=".folder")


class Archiving(Section):
    unused_days: int = S(7, "Archive models unused for", "int", "days", ge=0, le=3650)
    verify: Bool = S(False, "Verify stored files in the background", "bool", "reads every file once")
    downloads_to: Literal["auto", "1", "2", "3"] = S("auto", "Downloads go to", "choice", options=(
        ("auto", "First main with room"), ("1", "Built-in folder"), ("2", "Folder 2"), ("3", "Folder 3")))


class Models(Page):  # shown in Tools > Models, beside the models it acts on
    model_config = page("Models", "library", "tools")
    builtin: BuiltinFolder = section(BuiltinFolder, "Built-in folder")
    folder2: ExtraFolder = section(ExtraFolder, "Folder 2")
    folder3: ExtraFolder = section(ExtraFolder, "Folder 3")
    archiving: Archiving = section(Archiving, "Archiving")


class Machine(Section):  # the machine's processors and memory in the top bar (app/machine.py)
    load: Bool = S(True, "Show CPU and memory", "bool", "in the top bar")


class Comfy(Page):
    model_config = page("ComfyUI", "comfy")
    server: Server = section(Server, "")
    machine: Machine = section(Machine, "Machine")
    cards: Cards = section(Cards, "Several cards")
    side: Side = section(Side, "Inspect")
    tokens: Tokens = section(Tokens, "Downloads")
    explore: Explore = section(Explore, "Explore")


class Scan(Section):
    every_minutes: int = S(10, "Rescan everything every", "int", "minutes, 0 = never", ge=0, le=1440)
    min_age: int = S(1, "Leave files younger than", "int", "seconds", ge=0, le=3600)
    skip: Names = S([], "Folders to skip", "names", "comma separated")



class ImportPrefs(Section):
    # importing another ComfyShelf (app/importing): files fetched side by side, so many small ones are not one wait each
    parallel: int = S(4, "Files at once", "int", "importing another ComfyShelf", ge=1, le=16)


class Library(Page):
    model_config = page("Library", "library")
    scan: Scan = section(Scan, "Scan")
    imports: ImportPrefs = section(ImportPrefs, "Import")


class Scores(Section):
    on: Bool = S(False, "Automatic scores", "bool", "predicted stars for every image",
                 ask="Automatic scores need the CLIP model. The model is about 1 GB and is downloaded once from Hugging Face.")
    threads: int = S(4, "Threads", "int", ge=1, le=64)
    star_cuts: Cuts = S([4.5, 5.2, 5.8, 6.4], "Star cuts", "cuts", "score thresholds for 2 to 5 stars")


class Pages(Section):
    # in rows (a grouped Grid, the Matrix): a page is whole rows, added until it has both
    min_rows: int = S(10, "Rows per page, at least", "int", "grouped or in a Matrix", ge=1, le=500)
    min_images: int = S(200, "Images per page, at least", "int", "grouped or in a Matrix", ge=1, le=5000)


class Prompts(Section):
    # by prompt (a group, the Matrix): prompts this close share a row (similar.py)
    similar: int = S(0, "Similar prompts", "int", "characters apart, shown as one; 0: off", ge=0, le=200)


class Similar(Section):
    # "Similar" shows the images at least this close to one (0: anything, 100: the same); the slider on the page
    # starts here. One row per measure of likeness (looks/): a measure without a row uses its own default
    content: int = S(75, "Content", "int", "how close counts; 0-100", ge=0, le=100)
    composition: int = S(70, "Composition", "int", "how close counts; 0-100", ge=0, le=100)
    same: int = S(80, "Same picture", "int", "how close counts; 0-100", ge=0, le=100)


class Viewer(Section):
    # the side panel's picture and its full screen view
    fill_screen: Bool = S(True, "Full screen fills the monitor", "bool", "off: the browser window only")
    autoplay: Bool = S(True, "Play videos at once", "bool")
    loop: Bool = S(True, "Loop videos", "bool")


class Gallery(Page):
    model_config = page("Gallery", "gallery")
    viewer: Viewer = section(Viewer, "Viewer")
    scores: Scores = section(Scores, "Scores")
    pages: Pages = section(Pages, "Pages")
    prompts: Prompts = section(Prompts, "Prompts")
    similar: Similar = section(Similar, "Similar images")


class SeedPrefs(Section):
    random_count: int = S(10, "Random seeds", "int", "default count", ge=1, le=1000)
    range: Seeds = S("1-100", "Seed range", "seeds", "to start with")


class NewTask(Page):
    model_config = page("New task", "plus")
    seeds: SeedPrefs = section(SeedPrefs, "Seeds")


# enhancement: by hand (Enhance) and automatic (Auto enhance) have the same shape, never tied to each other
class ModelPick(Section):
    model: str = S("", "Default", "checkpoint")  # '': each image's own


class Sampling(Section):
    # each one set or left as each image's own, whatever the model: a distilled model wants its own few steps and CFG 1
    loras: Loras = S([], "LoRAs", "loras", needs="model.model")
    sampler: str = S("", "Sampler", "sampler")       # '': each image's own
    scheduler: str = S("", "Scheduler", "scheduler")
    steps: int | None = S(None, "Steps", "int", ge=1, le=150)
    cfg: float | None = S(None, "CFG", "float", ge=0, le=30)


SCALES = (1.0, 1.25, 1.5, 2.0)
Scale = Annotated[float, AfterValidator(lambda x: x if x in SCALES else _bad("one of " + ", ".join(f"{o:g}" for o in SCALES)))]


class Face(Section):
    denoise: float = S(0.3, "Denoise", "float", ge=0.05, le=1)
    add: Text = S("detailed eyes", "Add to prompt", "text")


class Textures(Section):
    denoise: float = S(0.35, "Denoise", "float", ge=0.05, le=1)
    add: Text = S("", "Add to prompt", "text")
    scale: Scale = S(1.5, "Scale", "select", options=SCALES)


class Hands(Section):
    denoise: float = S(0.4, "Denoise", "float", ge=0.05, le=1)
    add: Text = S("", "Add to prompt", "text")


class People(Section):
    denoise: float = S(0.3, "Denoise", "float", ge=0.05, le=1)
    add: Text = S("", "Add to prompt", "text")


UPSCALES = (1.5, 2.0, 3.0, 4.0)
UpScale = Annotated[float, AfterValidator(lambda x: x if x in UPSCALES else _bad("one of " + ", ".join(f"{o:g}" for o in UPSCALES)))]


class Upscaling(Section):
    model: str = S("", "Model", "upscaler")  # '': the best installed, '-': a plain resize
    scale: UpScale = S(2.0, "Scale", "select", options=UPSCALES)


class Enhance(Page):
    model_config = page("Enhance", "enhance", "tools")
    model: ModelPick = section(ModelPick, "Model")
    sampling: Sampling = section(Sampling, "Sampling")
    face: Face = section(Face, "Face")
    hands: Hands = section(Hands, "Hands")
    people: People = section(People, "People")
    textures: Textures = section(Textures, "Textures")
    upscale: Upscaling = section(Upscaling, "Upscale")


class InspectEngine(Section):
    slow: Bool = S(False, "Allow slow checkers", "bool", "too big for the GPU, or on a processor: minutes per image")


class Inspect(Page):
    model_config = page("Inspect", "inspect", "tools")
    engine: InspectEngine = section(InspectEngine, "Engine")


class AutoWhen(Section):
    mode: Literal["", "dry", "on"] = S("", "Mode", "choice", options=(("", "Off"), ("dry", "Dry run"), ("on", "On")))
    source: Literal["tasks", "all"] = S("tasks", "Images", "choice", options=(("tasks", "From New task"), ("all", "Every new image")))
    preset: str = S("", "Preset", "preset", options=(("cpu", "CPU only"), ("balanced", "Balanced"), ("gpu_fast", "GPU fast"),
                                                    ("gpu_quality", "GPU quality (slow)")))  # not kept: see PRESETS


class Quality(Section):
    min_stars: int = S(3, "Stars at least", "int", "yours, else predicted; 0: any", ge=0, le=5)
    min_aesthetic: float = S(0.0, "Aesthetic at least", "float", "0: any", ge=0, le=10)
    min_match: float = S(0.0, "Prompt match at least", "float", "0: any", ge=0, le=100)
    best_n: int = S(0, "Best of each batch", "int", "0: all that pass", ge=0, le=1000)
    best_pct: int = S(0, "Top % of each batch", "int", "0: all that pass", ge=0, le=100)


class AutoSteps(Section):
    face: Bool = S(True, "Face", "bool")
    hands: Bool = S(False, "Hands", "bool")
    people: Bool = S(False, "People", "bool")
    textures: Bool = S(True, "Textures", "bool")
    upscale: Bool = S(False, "Upscale", "bool")
    front: Bool = S(False, "Queue at the top", "bool")
    keep_original: Bool = S(False, "Keep the originals", "bool", "in the gallery")


class AutoFace(Face):
    denoise: float = S(0.3, "Denoise", "float", ge=0.05, le=1, needs="steps.face")
    add: Text = S("detailed eyes", "Add to prompt", "text", needs="steps.face")


class AutoTextures(Textures):
    denoise: float = S(0.35, "Denoise", "float", ge=0.05, le=1, needs="steps.textures")
    add: Text = S("", "Add to prompt", "text", needs="steps.textures")
    scale: Scale = S(1.5, "Scale", "select", options=SCALES, needs="steps.textures")


class AutoHands(Hands):
    denoise: float = S(0.4, "Denoise", "float", ge=0.05, le=1, needs="steps.hands")
    add: Text = S("", "Add to prompt", "text", needs="steps.hands")


class AutoPeople(People):
    denoise: float = S(0.3, "Denoise", "float", ge=0.05, le=1, needs="steps.people")
    add: Text = S("", "Add to prompt", "text", needs="steps.people")


class Upscale(Section):
    model: str = S("", "Model", "upscaler", needs="steps.upscale")  # '': the best installed, '-': a plain resize
    scale: UpScale = S(2.0, "Scale", "select", options=UPSCALES, needs="steps.upscale")


class Auto(Page):
    model_config = page("Auto enhance", "auto", "tools")
    when: AutoWhen = section(AutoWhen, "When")
    quality: Quality = section(Quality, "Quality")
    steps: AutoSteps = section(AutoSteps, "Steps")
    model: ModelPick = section(ModelPick, "Model")
    sampling: Sampling = section(Sampling, "Sampling")
    face: AutoFace = section(AutoFace, "Face")
    hands: AutoHands = section(AutoHands, "Hands")
    people: AutoPeople = section(AutoPeople, "People")
    textures: AutoTextures = section(AutoTextures, "Textures")
    upscale: Upscale = section(Upscale, "Upscale")


class VideoTemplate(BaseModel):  # an entry of a picture's Convert to video menu (app/converting.py)
    path: Annotated[str, AfterValidator(str.strip), Field(min_length=1, max_length=400)]  # the template (templates.file)
    name: Annotated[str, AfterValidator(str.strip), Field(min_length=1, max_length=60)]   # the menu entry
    description: Annotated[str, AfterValidator(str.strip), Field(max_length=800)] = ""     # shown on hovering it


VideoTemplates = Annotated[list[VideoTemplate], Field(max_length=20)]
_VIDEO = "local:shelf/Video/"
VIDEO_TEMPLATES = [
    {"path": _VIDEO + "wan22_image_to_video.json", "name": "Wan 2.2, 4 steps",
     "description": "About 5 seconds from the picture, quick. The picture is the first frame. Describe what moves and how the camera moves."},
    {"path": _VIDEO + "wan22_image_to_video_varied.json", "name": "Wan 2.2, more variety",
     "description": "About 5 seconds that differ more from seed to seed and follow the prompt closer. Slower than 4 steps."},
    {"path": _VIDEO + "wan22_story_3_parts.json", "name": "Wan 2.2, a story in 3 parts",
     "description": "About 15 seconds told in your own words, in any language. The story is split into 3 parts of about 5 seconds each."},
    *(LONG_VIDEOS := [
        {"path": _VIDEO + "wan22_long_video_svi.json", "name": "Long video, a prompt per part",
         "description": "Any length, in parts of about 5 seconds, each with its own prompt. The same person and clothes from start to end. Wan 2.2 with SVI."},
        {"path": _VIDEO + "wan22_long_story_svi.json", "name": "Long story from your words",
         "description": "Any length, told once in your own words. The story is split into parts of about 5 seconds. The same person and clothes from start to end. Wan 2.2 with SVI."},
    ]),
    *(LTX_VIDEOS := [
        {"path": _VIDEO + "ltx25_image_to_video.json", "name": "LTX-2.5, with sound",
         "description": "About 5 seconds with its sound: voices, the place, music. Describe what moves and what is heard."},
        {"path": _VIDEO + "ltx25_long_video.json", "name": "Long video with sound (LTX-2.5)",
         "description": "Any length with its sound, in parts of 8 seconds, each with its own prompt. The motion goes on from part to part."},
    ]),
    *(H3_VIDEOS := [
        {"path": _VIDEO + "h3_image_to_video.json", "name": "MiniMax H3, with sound",
         "description": "About 5 seconds with stereo sound. Describe what happens in order, the camera and the audio."},
        {"path": _VIDEO + "h3_long_video.json", "name": "Long video with sound (MiniMax H3)",
         "description": "Up to about a minute with stereo sound, made as one video with no seams. Describe the whole video in order in one prompt."},
    ]),
]


class ConvertMenu(Section):
    entries: VideoTemplates = S(VIDEO_TEMPLATES, "Menu entries", "video_templates")


class Convert(Page):
    model_config = page("Convert to video", "play", "tools")
    menu: ConvertMenu = section(ConvertMenu, "")


class Reach(Section):
    level: Literal["local", "lan", "everywhere"] = S("local", "Reach", "choice",
                                                      options=(("local", "This machine only"), ("lan", "The local network"), ("everywhere", "Everywhere")))


class Guest(Section):  # a user with no password, for whoever reaches the page, when it is open to everywhere
    on: Bool = S(False, "Guest", "bool", "anyone reaching the page may use a shared space, without a password")
    max_waiting: int = S(3, "Jobs waiting at once", "int", ge=1, le=100)
    max_per_day: int = S(50, "Jobs per day", "int", ge=1, le=10000)


class Access(Page):  # drawn by its own page (web/src/features/access), not the generic one
    model_config = page("Access", "lock", "none")
    where: Reach = section(Reach, "Where from")
    guest: Guest = section(Guest, "Guest")


class Push(Section):
    on: Bool = S(True, "Push services", "bool", "Delivered encrypted by Google, Apple or Mozilla")


class Notify(Page):  # drawn by its own page (web/src/features/notify), not the generic one
    model_config = page("Notifications", "bell", "none")
    push: Push = section(Push, "Push")


class Prefs(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    access: Access = Field(default_factory=Access)
    notify: Notify = Field(default_factory=Notify)
    comfy: Comfy = Field(default_factory=Comfy)
    models: Models = Field(default_factory=Models)
    library: Library = Field(default_factory=Library)
    gallery: Gallery = Field(default_factory=Gallery)
    new_task: NewTask = Field(default_factory=NewTask)
    enhance: Enhance = Field(default_factory=Enhance)
    auto: Auto = Field(default_factory=Auto)
    convert: Convert = Field(default_factory=Convert)
    inspect: Inspect = Field(default_factory=Inspect)


def _walk():
    """(path, page class, section class, field name, field info) of every setting, in the window's order."""
    for pn, pf in Prefs.model_fields.items():
        for sn, sf in pf.annotation.model_fields.items():
            for fn, f in sf.annotation.model_fields.items():
                yield f"{pn}.{sn}.{fn}", pf.annotation, sf, fn, f


FIELDS = {path: (pcls, sf, fn, f) for path, pcls, sf, fn, f in _walk()}
DEFAULTS = Prefs()


def _value(p: BaseModel, path: str) -> Any:
    for part in path.split("."):
        p = getattr(p, part)
    return p


def default(path: str) -> Any:
    return _value(DEFAULTS, path)


def options(path: str) -> list:
    return FIELDS[path][3].json_schema_extra["options"]


# A preset sets every setting of its page but those in its own section: the defaults, with its changes. The
# preset shown is the one all of whose values are in use, else none (Custom). Upscaler '-': a plain resize.
def _preset(changes: dict[str, Any]) -> dict[str, Any]:
    out = {p: default(p) for p in FIELDS if p.startswith("auto.") and not p.startswith("auto.when.")}
    return out | {f"auto.{k}": v for k, v in changes.items()}


PRESETS = {"auto.when.preset": {
    # few images get through, each with the cheapest passes: a face fix and a plain resize
    "cpu": _preset({"quality.best_n": 2, "steps.textures": False, "steps.upscale": True, "upscale.model": "-"}),
    "balanced": _preset({"quality.best_n": 3, "textures.scale": 1.25, "textures.denoise": 0.3}),
    "gpu_fast": _preset({}),
    "gpu_quality": _preset({"face.denoise": 0.35, "steps.upscale": True}),
}}

KEY = "pref:"
_now: Prefs | None = None
_lock = threading.Lock()
_hooks: dict[str, list[Callable[[Any], None]]] = {}


def _build(values: dict[str, Any]) -> Prefs:
    """Prefs from {path: value} (missing: the default)."""
    tree: dict = {}
    for path, v in values.items():
        page, sec, name = path.split(".")
        tree.setdefault(page, {}).setdefault(sec, {})[name] = v
    return Prefs.model_validate(tree)


def now() -> Prefs:
    """The settings in use (read once, then kept up to date by put())."""
    global _now
    with _lock:
        if _now is None:
            rows = db.connect().execute("SELECT key, value FROM settings WHERE key LIKE ?", (KEY + "%",)).fetchall()
            stored = {r["key"][len(KEY):]: json.loads(r["value"]) for r in rows}
            ok = {}
            for path, v in stored.items():  # one that no longer checks (or no longer exists) is back to its default
                if path in FIELDS and not FIELDS[path][3].json_schema_extra["kind"] == "preset":
                    try:
                        _build({path: v})
                        ok[path] = v
                    except ValidationError:
                        pass
            _now = _build(ok)
        return _now


def get(path: str) -> Any:
    return _value(now(), path)


def sorted_dir(settings) -> Path:
    """Where the mover files images: the first scanned folder (output/), under <space>/images/<collection>/ (users.folder, naming.place),
    so moves are renames."""
    return settings.scan_dirs[0]


def forget() -> None:
    """Read them again (another database: tests)."""
    global _now
    _now = None


def _message(e: ValidationError, f) -> str:
    """What's wrong, in a few words."""
    err = e.errors()[0]
    kind, lo, hi = err["type"], next((m.ge for m in f.metadata if isinstance(m, Ge)), None), next((m.le for m in f.metadata if isinstance(m, Le)), None)
    if kind == "pref":
        return err["msg"]
    if kind in ("greater_than_equal", "less_than_equal"):
        inner = [x for x in err["loc"][3:] if isinstance(x, str)]  # a part of the value (a LoRA's strength)
        if inner or lo is None or hi is None:
            bound = f"at least {err['ctx']['ge']:g}" if "ge" in err["ctx"] else f"at most {err['ctx']['le']:g}"
            return f"{inner[-1]}: {bound}" if inner else bound
        return f"{lo:g} to {hi:g}"
    if kind in ("int_from_float",):
        return "a whole number"
    if kind.startswith(("int_", "float_")):
        return "a number"
    if kind.startswith("bool"):
        return "on or off"
    if kind == "literal_error":
        return "one of " + ", ".join(label for _, label in f.json_schema_extra["options"])
    if kind == "string_too_long":
        return "at most 200 characters"
    return err["msg"]


def check(path: str, value: Any) -> Any:
    """The value as stored, or PrefError saying what's wrong."""
    if path not in FIELDS:
        raise PrefError(f"no setting {path}")
    f = FIELDS[path][3]
    if f.json_schema_extra["kind"] in ("int", "float") and value is None and f.default is None:
        return None  # a number that may be left unset (each image's own)
    if f.json_schema_extra["kind"] in ("int", "float") and (isinstance(value, bool) or value in (None, "")):
        raise PrefError("a number")
    try:
        v = _value(_build({path: value}), path)
    except ValidationError as e:
        raise PrefError(_message(e, f)) from None
    return v.model_dump() if isinstance(v, BaseModel) else [x.model_dump() if isinstance(x, BaseModel) else x for x in v] if isinstance(v, list) else v


def put(path: str, value: Any) -> Any:
    """Store a setting (None: back to the default) and run its hooks. Returns the value now in use."""
    global _now
    if path not in FIELDS:
        raise PrefError(f"no setting {path}")
    if FIELDS[path][3].json_schema_extra["kind"] == "preset":  # not kept: it sets the settings it names
        if value not in PRESETS[path]:
            raise PrefError("one of " + ", ".join(label for _, label in options(path)))
        for k, x in PRESETS[path][value].items():
            put(k, None if x == default(k) else x)
        return value
    v = default(path) if value is None else check(path, value)
    c = db.connect()
    if value is None:
        c.execute("DELETE FROM settings WHERE key=?", (KEY + path,))
    else:
        db.set_setting(c, KEY + path, json.dumps(v))
    c.commit()
    old = get(path)
    with _lock:
        values = {p: _dump(_value(_now, p)) for p in FIELDS if FIELDS[p][3].json_schema_extra["kind"] != "preset"} | {path: v}
        _now = _build(values)
    if get(path) != old:
        for fn in _hooks.get(path, []):
            fn(get(path))
    return _dump(get(path))


# ---------------------------------------------------------------- a user's own settings
USER = ("new_task.", "gallery.pages.", "gallery.prompts.", "gallery.similar.", "convert.")  # these belong to each user and affect only that user; every other setting is the system's (root's)


def own(path: str) -> bool:
    return path.startswith(USER)


def _user() -> int | None:
    from . import users
    w = users.current()
    return w.user["id"] if w else None


def mine(path: str) -> Any:
    """A setting as the request's user has it: their own value of a user setting, else the value everyone starts with."""
    uid = _user()
    if own(path) and uid is not None:
        r = db.connect().execute("SELECT value FROM settings WHERE key = ?", (f"{KEY[:-1]}@{uid}:{path}",)).fetchone()
        if r:
            try:
                return _dump(check(path, json.loads(r["value"])))
            except (PrefError, ValueError):
                pass
    return _dump(get(path))


def put_mine(path: str, value: Any) -> Any:
    """A user's own value of a user setting (None: back to what everyone starts with). Other settings: put()."""
    uid = _user()
    if not own(path) or uid is None:
        return put(path, value)
    if path not in FIELDS:
        raise PrefError(f"no setting {path}")
    c, key = db.connect(), f"{KEY[:-1]}@{uid}:{path}"
    if value is None:
        c.execute("DELETE FROM settings WHERE key = ?", (key,))
    else:
        db.set_setting(c, key, json.dumps(check(path, value)))
    c.commit()
    return mine(path)


def _dump(v: Any) -> Any:
    return [x.model_dump() if isinstance(x, BaseModel) else x for x in v] if isinstance(v, list) else v


def on(paths: str | tuple[str, ...], fn: Callable[[Any], None]) -> None:
    """Call fn(new value) when one of these settings changes."""
    for k in (paths,) if isinstance(paths, str) else paths:
        assert k in FIELDS, k
        _hooks.setdefault(k, []).append(fn)


def preset_in_use(path: str) -> str:
    """The preset whose values are all in use, or '' (Custom)."""
    return next((name for name, sets in PRESETS[path].items() if all(_dump(get(k)) == x for k, x in sets.items())), "")


def secret(path: str) -> bool:
    """A setting that is never sent back to a page (an account's key): only whether it is set."""
    f = FIELDS.get(path)
    return bool(f) and f[3].json_schema_extra["kind"] == "secret"


def shown(path: str, value):
    """A setting's value as a page may see it: a secret's is never sent, even to root."""
    return "" if secret(path) else value


def listing() -> list[dict]:
    """For the settings window: each setting, how to show it, and its value (the window is drawn from this). A
    secret's value is never included: `set` says whether it has one."""
    out = []
    for path, (pcls, sf, _name, f) in FIELDS.items():
        x = f.json_schema_extra
        pg, sec = path.split(".")[:2]
        needs = x["needs"] and (f"{pg}.{sec}{x['needs']}" if x["needs"].startswith(".") else f"{pg}.{x['needs']}")
        out.append({
            "key": path, "group": pcls.model_config["title"], "icon": pcls.model_config["json_schema_extra"]["icon"],
            "place": pcls.model_config["json_schema_extra"]["place"],
            "section": sf.title, "label": f.title, "kind": x["kind"], "hint": f.description or "",
            "default": _dump(default(path)), "options": x["options"], "needs": needs, "ask": x.get("ask", ""),
            "min": next((m.ge for m in f.metadata if isinstance(m, Ge)), None), "max": next((m.le for m in f.metadata if isinstance(m, Le)), None),
            "value": preset_in_use(path) if x["kind"] == "preset" else shown(path, mine(path)),
            "set": bool(get(path)) if x["kind"] == "secret" else None, "own": own(path),
        })
    return out
