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


def S(default: Any, label: str, kind: str, hint: str = "", options: tuple = (), needs: str = "", ask: str = "", tip: str = "",
      **constraints) -> Any:
    """A setting: its default, its row in the window (label, kind: which field, hint, options) and another
    setting of its page that must be set for this one to matter (needs, as section.field, or .field in the same section). ask: what turning it on
    does that deserves a yes first (a download, say): the page asks with these words. tip: what it does, in a sentence or
    two, shown on its label (a label cannot say it all)."""
    return Field(default, title=label, description=hint,
                 json_schema_extra={"kind": kind, "options": [list(o) if isinstance(o, tuple) else o for o in options], "needs": needs, "ask": ask,
                                    "tip": tip},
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
ServerUrl = Annotated[str, AfterValidator(lambda v: _url(v) if v.strip() else ""), Field(max_length=300)]  # one may be left out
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
    url: Url = S(os.environ.get("COMFY_URL", "http://127.0.0.1:8188"), "Address", "url", tip='Where ComfyShelf reaches ComfyUI. Change it only to use a ComfyUI that runs elsewhere.')  # Docker: the stack's engine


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
    sources: Sources = S(_source_defaults(), "Search models in", "checks", options=_source_options(), tip='The sites Explore searches for models, and New task looks on for a missing file.')
    huggingface: Text = S("", "Hugging Face token", "secret", "For gated models", tip="Your Hugging Face access token. Some models download only with it, after you accept their license on the model's page.")
    civitai: Text = S("", "Civitai API key", "secret", ".com and .red", tip='Your Civitai API key. Many Civitai models download only with it. The same key works on civitai.com and civitai.red.')


class Explore(Section):  # the Explorer (app/explore)
    adult: Bool = S(False, "Adult content", "bool", "NSFW switch in Explore", tip='Shows models and pictures marked as adult in Explore. Off hides them, and the prompt helper writes nothing sexual.')


class Cards(Section):  # a machine with several cards: which waiting job a free card takes (app/dispatch.py, app/engines.py)
    affinity: Bool = S(True, "Prefer the loaded model", "bool", "a card takes a job it has the model for", tip='A free card takes a waiting job whose model it already has loaded, even if other jobs are ahead of it. Loading a model can take longer than the job. Wait for a card with room is a separate setting.')
    fit: Bool = S(True, "Wait for a card with room", "bool", "a big job waits for a card it fits", tip="A job that needs more memory than a free card has waits for a card it fits, and the free card takes a smaller job behind it. When this is off, the free card takes the job anyway. The job then runs slower, or fails when the card runs out of memory.")
    margin: int = S(6, "Memory kept free", "int", "% of the machine's memory", ge=0, le=50, tip="A job starts beside another only when the machine's memory has room for both with this much to spare. Raise it if engines are still stopped for lack of memory. Lower it if a card waits while memory is free.")
    first_try: int = S(85, "Room needed on a first try", "int", "% of what the job was seen to take", ge=50, le=100, tip="A job starts beside another when this share of the memory it was seen to take is free. The figure is a peak the job holds only for a moment, so less is often enough. A job that ran out of memory is tried again with all of it free. 100 never takes the chance.")
    video_release: int = S(0, "Free memory during video jobs", "int", "% of the machine's memory, 0 = off", ge=0, le=80, tip="A video job lets go of models it no longer needs, such as its text encoder, when free memory falls below this share. 40 suits two engines on one machine. A model let go loads again when next needed. 0 is ComfyUI's own behaviour.")
    window: int = S(20, "Look ahead", "int", "jobs", ge=1, le=500, tip='How far down the queue a free card looks for a job with its model loaded.')
    max_skips: int = S(10, "Passed over at most", "int", "times", ge=0, le=1000, tip='How many times a job can be passed over by jobs behind it. After that, the next free card takes it whatever model it needs.')
    fails: int = S(3, "Set a card aside after", "int", "failures in a row", ge=1, le=100, tip='A card whose jobs fail this many times in a row stops taking jobs for a while, so one broken card does not fail the whole queue.')
    aside: int = S(60, "Try the card again after", "int", "seconds", ge=1, le=86400, tip='How long a card that was set aside waits before it takes jobs again.')
    stalled: int = S(30, "Take a job back after", "int", "minutes without a sign of work, 0 = never", ge=0, le=1440, tip="A running job whose engine reports no step, no preview and no log line for this long goes back in line, and that engine is restarted. A failed graphics driver leaves a job like that. Raise it if your longest jobs have silent stretches longer than this.")
    speed: Bool = S(False, "Every card on one job", "bool", "experimental", tip='A job alone in the queue runs on every card at once, each card working part of every step. Only jobs with CFG above 1 gain from it. Experimental.')
    speed_after: int = S(20, "Only for jobs longer than", "int", "seconds", ge=0, le=86400, tip='Every card on one job is used only for jobs expected to take longer than this. Shorter jobs lose more time moving models than they gain.')


SIDE_COUNTS = ("auto", *(str(n) for n in range(17)))  # Auto, or a number for every card (0: off)


class Side(Section):  # small engines beside each card's, for quick jobs that must not wait in line (app/side.py)
    per_card: Literal[SIDE_COUNTS] = S("auto", "Side engines per card", "choice", "for Counts",
                                       options=(("auto", "Auto"), ("0", "Off"), *((str(n), str(n)) for n in range(1, 17))), tip="Small extra engines on each card for quick jobs, such as Inspect's counts, so they never wait behind a long job. Auto starts them only while such jobs wait, and only while the card has memory to spare.")
    reserve: int = S(0, "Card for Inspect", "int", "card number, 0 = none", ge=0, le=16, tip='Keeps one card for Inspect while Inspect jobs wait. The card takes other jobs again when none waits. Another card with nothing of its own to run takes Inspect jobs too. 0 keeps no card.')
    per_job: int = S(1, "Images per Inspect job", "int", "images", ge=1, le=64, tip='How many images one Inspect job checks. More images per job means fewer jobs and less waiting between them, but each job takes longer.')


ROLES = (("main", "Main"), ("archive", "Archive"), ("backup", "Backup"))


class BuiltinFolder(Section):  # the models folder in ComfyShelf's own folder: a main one, out of the box (app/folders.py)
    max_gb: int = S(0, "Max size", "int", "GB, 0 = no limit", ge=0, le=1_000_000, tip='When the models here take more than this, the models unused longest move to the archive or backup folder. 0 means no limit.')


class ExtraFolder(Section):  # model folder 2 or 3: elsewhere (another drive), with a role (app/folders.py)
    folder: HostFolder = S("", "Folder", "text", "empty = off", tip='A folder on the machine for models, usually on another drive. Empty turns this folder off. Saving restarts ComfyShelf.')
    role: Literal["main", "archive", "backup"] = S("main", "Role", "choice", options=ROLES, needs=".folder", tip='Main: ComfyUI loads models from it. Archive: it takes models pushed out of a full main. Backup: it keeps a copy of every model, and takes models pushed out of a full main.')
    max_gb: int = S(0, "Max size", "int", "GB, 0 = no limit", ge=0, le=1_000_000, needs=".folder", tip='When the models in this main folder take more than this, the models unused longest move to the archive or backup folder. 0 means no limit.')


class Archiving(Section):
    verify: Bool = S(False, "Verify stored files in the background", "bool", "reads every file once", tip='Reads every file in the archive or backup folder in full once, to check it. This takes hours for a large folder, and is not needed to keep models safe.')
    downloads_to: Literal["auto", "1", "2", "3"] = S("auto", "Downloads go to", "choice", options=(
        ("auto", "First main with room"), ("1", "Built-in folder"), ("2", "Folder 2"), ("3", "Folder 3")), tip='The main folder new downloads go to. First main with room picks the first main folder under its max size.')


class Models(Page):  # shown in Library > Models, beside the models it acts on
    model_config = page("Models", "library", "tools")
    builtin: BuiltinFolder = section(BuiltinFolder, "Built-in folder")
    folder2: ExtraFolder = section(ExtraFolder, "Folder 2")
    folder3: ExtraFolder = section(ExtraFolder, "Folder 3")
    archiving: Archiving = section(Archiving, "Archiving")


class Failed(Section):  # failed jobs, kept until seen to (app/failed.py)
    kept: int = S(5000, "Failed jobs kept", "int", "jobs", ge=0, le=1000000, tip='A job that fails is kept with its workflow and its error, so it can be queued again or opened as a new task. When more than this many are kept, the oldest are removed.')


class Disk(Section):  # room kept on the disks jobs write to (app/room.py)
    keep_free: float = S(2, "Keep free on the disk", "float", "GB", ge=0, le=10000, tip="No job starts while the disk with the output folder or ComfyShelf's data has less than this free. The queue goes on by itself once there is room. Raise it for long videos, whose files are large.")


class Machine(Section):  # the machine's processors and memory in the status bar (app/machine.py)
    load: Bool = S(True, "Show CPU and memory", "bool", "in the status bar", tip='Shows how busy the processor and memory are, in the status bar along the bottom.')


class Writing(Section):  # language models that write (app/prompting/servers.py)
    server: ServerUrl = S("http://127.0.0.1:11434", "Language model server", "text", "empty = none",
                          tip="The address of a language model server, such as Ollama, llama.cpp, LM Studio or vLLM. Its models are offered wherever a language model writes. "
                              "The address shown at first is where Ollama answers on this machine. What is written is sent to that server.")
    key: Text = S("", "Server key", "secret", "if it asks for one", needs=".server", tip="The key the language model server asks for. A server on your own machine rarely needs one.")
    cloud: Bool = S(False, "Cloud language models", "bool", "text leaves this machine", ask="Anyone who chooses a cloud model sends the prompt or the story to that service. Offer cloud models?",
                    tip="Offers a service's models wherever a language model writes. No card is waited for. Whoever chooses one sends the prompt or the story to that service, and nothing else. The models of this machine stay offered.")
    cloud_server: ServerUrl = S("", "Cloud address", "text", "a service that answers as OpenAI's API does", needs=".cloud",
                                tip="The address of the service, as the service gives it for OpenAI's API. Most end in /v1.")
    cloud_key: Text = S("", "Cloud key", "secret", "", needs=".cloud", tip="The key the service gave you. Only ComfyShelf's server reads the key. The pages of other users never get it.")
    cloud_models: Text = S("", "Cloud models", "text", "names, separated by commas", needs=".cloud",
                           tip="Which of the service's models are offered, by the names the service uses. With none named, every model the service lists is offered, which can be hundreds.")
    temperature: float = S(0.4, "Temperature", "float", "0 = the same each time", ge=0, le=2, tip="How freely a language model chooses its words. Low values keep to the instructions. High values surprise more, and break the form of an answer more often.")
    top_p: float = S(0.9, "Top P", "float", "", ge=0.05, le=1, tip="Only the likeliest words are chosen from, until they add up to this share. Lower is safer and plainer.")
    top_k: int = S(40, "Top K", "int", "words", ge=1, le=1000, tip="How many of the likeliest words each word is chosen from. OpenAI's API has no such setting, so servers that use it ignore this.")
    repeat: float = S(1.05, "Repetition penalty", "float", "1 = none", ge=0.5, le=2, tip="Keeps a language model from saying the same words again and again. High values make it avoid names it needs. Servers that use OpenAI's API ignore this.")
    think: Bool = S(False, "Think first", "bool", "slower", tip="Lets a language model that can reason do so before it answers. Answers follow long instructions better, and take several times longer.")
    length: int = S(100, "Length of answers", "int", "% of the usual", ge=25, le=1000, tip="How long an answer may get. Raise it when answers stop before the end, such as a long script.")
    context: int = S(0, "Context", "int", "tokens, 0 = as needed", ge=0, le=1048576, tip="How much text the language model holds at once, asked of Ollama. As needed is worked out from the length of what is asked. A larger one takes more memory.")


class Comfy(Page):
    model_config = page("ComfyUI", "comfy")
    server: Server = section(Server, "")
    machine: Machine = section(Machine, "Machine")
    disk: Disk = section(Disk, "Disk space")
    failed: Failed = section(Failed, "Failed jobs")
    cards: Cards = section(Cards, "Several cards")
    side: Side = section(Side, "Inspect")
    writing: Writing = section(Writing, "Language models")
    tokens: Tokens = section(Tokens, "Downloads")
    explore: Explore = section(Explore, "Explore")


class Scan(Section):
    every_minutes: int = S(10, "Rescan everything every", "int", "minutes, 0 = never", ge=0, le=1440, tip='ComfyShelf sees new files at once. A full rescan also catches files changed while it was not running. 0 never rescans.')
    min_age: int = S(1, "Leave files younger than", "int", "seconds", ge=0, le=3600, tip='A file is added only once it is this old, so a file still being written is not read half done.')
    skip: Names = S([], "Folders to skip", "names", "comma separated", tip='Folders inside the output folder that are never added to the gallery, such as temp.')



class ImportPrefs(Section):
    # importing another ComfyShelf (app/importing): files fetched side by side, so many small ones are not one wait each
    parallel: int = S(4, "Files at once", "int", "importing another ComfyShelf", ge=1, le=16, tip='How many files are copied at the same time when importing another ComfyShelf. More is faster over a slow network with many small files.')


class OutputPrefs(Section):  # the output folder elsewhere (app/output_folder.py: ./shelf output, through the builder)
    folder: HostFolder = S("", "Output folder", "text", "empty = inside ComfyShelf's data", tip="Where generated images and videos are kept, such as a large drive. Thumbnails and the library stay in ComfyShelf's data folder. Changing it moves the files there and restarts ComfyShelf.")


class InputPrefs(Section):  # the engine's input folder kept clean (app/input_folder.py)
    clean: Bool = S(True, "Clean up the engine's input folder", "bool", tip="Pictures handed to the engine for a job are removed once no job needs them. ComfyShelf puts them back from the library when a job needs one again.")
    keep_hours: int = S(24, "Keep other files for", "int", "hours", ge=1, le=24 * 365, tip="Files ComfyShelf cannot put back, such as a file uploaded on the canvas, are removed once no job has needed them for this long.")


class Library(Page):
    model_config = page("Library", "library")
    output: OutputPrefs = section(OutputPrefs, "Output folder")
    input: InputPrefs = section(InputPrefs, "Engine input folder")
    scan: Scan = section(Scan, "Scan")
    imports: ImportPrefs = section(ImportPrefs, "Import")


class Scores(Section):
    on: Bool = S(False, "Automatic scores", "bool", "predicted stars for every image",
                 ask="Automatic scores need the CLIP model. The model is about 1 GB and is downloaded once from Hugging Face.", tip='Gives every image predicted stars, from a model that judges how good a picture looks. Your own stars always come first.')
    threads: int = S(4, "Threads", "int", ge=1, le=64, tip='Processor threads used for scoring. More is faster but leaves less for everything else.')
    star_cuts: Cuts = S([4.5, 5.2, 5.8, 6.4], "Star cuts", "cuts", "score thresholds for 2 to 5 stars", tip='The predicted score an image needs for 2, 3, 4 and 5 stars. Raise them to give fewer stars.')


class Pages(Section):
    # in rows (a grouped Grid, the Matrix): a page is whole rows, added until it has both
    min_rows: int = S(10, "Rows per page, at least", "int", "grouped or in a Matrix", ge=1, le=500, tip='When the gallery is grouped or in a Matrix, a page holds at least this many rows.')
    min_images: int = S(200, "Cards per page, at least", "int", "grouped or in a Matrix", ge=1, le=5000, tip='When the gallery is grouped or in a Matrix, a page holds at least this many cards, adding rows until it does.')


class Prompts(Section):
    # by prompt (a group, the Matrix): prompts this close share a row (similar.py)
    similar: int = S(0, "Similar prompts", "int", "characters apart, shown as one; 0: off", ge=0, le=200, tip='Prompts that differ by at most this many characters are shown as one prompt. 0 keeps every prompt apart.')


class Similar(Section):
    # "Similar" shows the images at least this close to one (0: anything, 100: the same); the slider on the page
    # starts here. One row per measure of likeness (looks/): a measure without a row uses its own default
    content: int = S(75, "Content", "int", "how close counts; 0-100", ge=0, le=100, tip='How close an image must be in what it shows to appear under Similar content. Higher shows fewer, closer images.')
    composition: int = S(70, "Composition", "int", "how close counts; 0-100", ge=0, le=100, tip='How close an image must be in its layout and shapes to appear under Similar composition. Higher shows fewer, closer images.')
    same: int = S(80, "Same picture", "int", "how close counts; 0-100", ge=0, le=100, tip='How close an image must be to count as the same picture, such as an upscale or a small edit. Higher shows fewer, closer images.')


class Viewer(Section):
    # the side panel's picture and its full screen view
    fill_screen: Bool = S(True, "Full screen fills the monitor", "bool", "off: the browser window only", tip='Full screen fills the whole monitor. Off fills only the browser window.')
    autoplay: Bool = S(True, "Play videos at once", "bool", tip='Videos start playing when they are opened.')
    loop: Bool = S(True, "Loop videos", "bool", tip='Videos start again when they end.')


class Gallery(Page):
    model_config = page("Gallery", "gallery")
    viewer: Viewer = section(Viewer, "Viewer")
    scores: Scores = section(Scores, "Scores")
    pages: Pages = section(Pages, "Pages")
    prompts: Prompts = section(Prompts, "Prompts")
    similar: Similar = section(Similar, "Similar images")


class SeedPrefs(Section):
    random_count: int = S(10, "Random seeds", "int", "default count", ge=1, le=1000, tip='How many random seeds New task offers to start with.')
    range: Seeds = S("1-100", "Seed range", "seeds", "to start with", tip='The seeds New task offers to start with when seeds are typed as a list, such as 1-100.')


# The settings of the windows that queue work (New task, Enhance), as More settings groups them (web/src/features/
# task/more.ts): each one shown in the window itself, or in More settings, the same for every workflow that has it
TASK_FIELDS = (("workflow", "Workflow"), ("steps", "Steps"), ("cfg", "CFG"), ("guidance", "Guidance"), ("seconds", "Seconds"), ("sampler", "Sampler"),
               ("scheduler", "Scheduler"), ("shift", "Shift"), ("switch", "Second pass from step"), ("encoders", "Text encoders"),
               ("vae", "VAE"), ("colour", "Colour matching"))
TaskFields = Annotated[list[str], BeforeValidator(lambda v: [x for x in _names(v) if x in dict(TASK_FIELDS)])]


class TaskWindow(Section):
    more: TaskFields = S(["workflow", "sampler", "scheduler", "shift", "switch", "encoders", "vae", "colour"], "In More settings", "checks", options=TASK_FIELDS,
                         tip="The settings New task, Enhance and the template windows keep in their More settings window, to keep those windows short. "
                             "The others are always shown, in the same place for every model.")


class NewTask(Page):
    model_config = page("New task", "plus")
    seeds: SeedPrefs = section(SeedPrefs, "Seeds")
    window: TaskWindow = section(TaskWindow, "Window")


# enhancement: by hand (Enhance) and automatic (Auto enhance) have the same shape, never tied to each other
class ModelPick(Section):
    model: str = S("", "Default", "checkpoint", tip="The model used to redraw parts of an image. Empty uses each image's own model.")  # '': each image's own


class Sampling(Section):
    # each one set or left as each image's own, whatever the model: a distilled model wants its own few steps and CFG 1
    loras: Loras = S([], "LoRAs", "loras", needs="model.model", tip="LoRAs added when redrawing. Each image's own LoRAs are used when this is empty.")
    sampler: str = S("", "Sampler", "sampler", tip="The sampler used to redraw. Empty uses each image's own.")       # '': each image's own
    scheduler: str = S("", "Scheduler", "scheduler", tip="The scheduler used to redraw. Empty uses each image's own.")
    steps: int | None = S(None, "Steps", "int", ge=1, le=150, tip="The steps used to redraw. Empty uses each image's own. A fast model needs its own few steps.")
    cfg: float | None = S(None, "CFG", "float", ge=0, le=30, tip="The CFG used to redraw. Empty uses each image's own. A fast model needs CFG 1.")


SCALES = (1.0, 1.25, 1.5, 2.0)
Scale = Annotated[float, AfterValidator(lambda x: x if x in SCALES else _bad("one of " + ", ".join(f"{o:g}" for o in SCALES)))]


class Face(Section):
    denoise: float = S(0.3, "Denoise", "float", ge=0.05, le=1, tip='How much of each face is drawn again. Low keeps the face and adds detail. High can change who it is.')
    add: Text = S("detailed eyes", "Add to prompt", "text", tip="Words added to the image's prompt while faces are redrawn.")


class Textures(Section):
    denoise: float = S(0.35, "Denoise", "float", ge=0.05, le=1, tip='How much of the whole picture is drawn again. Low adds fine detail. High changes what it shows.')
    add: Text = S("", "Add to prompt", "text", tip="Words added to the image's prompt while textures are redrawn.")
    scale: Scale = S(1.5, "Scale", "select", options=SCALES, tip='The picture is redrawn this many times larger, then brought back to its size. Larger adds finer detail and takes longer.')


class Hands(Section):
    denoise: float = S(0.4, "Denoise", "float", ge=0.05, le=1, tip='How much of each hand is drawn again. Hands often need more than faces to fix their fingers.')
    add: Text = S("", "Add to prompt", "text", tip="Words added to the image's prompt while hands are redrawn.")


class People(Section):
    denoise: float = S(0.3, "Denoise", "float", ge=0.05, le=1, tip='How much of each person is drawn again. Low adds detail. High can change their pose and clothes.')
    add: Text = S("", "Add to prompt", "text", tip="Words added to the image's prompt while people are redrawn.")


UPSCALES = (1.5, 2.0, 3.0, 4.0)
UpScale = Annotated[float, AfterValidator(lambda x: x if x in UPSCALES else _bad("one of " + ", ".join(f"{o:g}" for o in UPSCALES)))]


class Upscaling(Section):
    model: str = S("", "Model", "upscaler", tip='The upscale model. Empty uses the best one installed. A plain resize uses none.')  # '': the best installed, '-': a plain resize
    scale: UpScale = S(2.0, "Scale", "select", options=UPSCALES, tip='How many times larger the result is.')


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
    slow: Bool = S(False, "Allow slow checkers", "bool", "too big for the GPU, or on a processor: minutes per image", tip="Lets Inspect use checkers that do not fit in the card's memory or run on the processor. They take minutes per image.")


class Inspect(Page):
    model_config = page("Inspect", "inspect", "tools")
    engine: InspectEngine = section(InspectEngine, "Engine")


class AutoWhen(Section):
    mode: Literal["", "dry", "on"] = S("", "Mode", "choice", options=(("", "Off"), ("dry", "Dry run"), ("on", "On")), tip='Off: nothing happens. Dry run: shows what would be enhanced, without doing it. On: enhances new images that pass Quality.')
    source: Literal["tasks", "all"] = S("tasks", "Images", "choice", options=(("tasks", "From New task"), ("all", "Every new image")), tip='Which new images are enhanced: only those made from New task, or every new image, including those made in ComfyUI.')
    preset: str = S("", "Preset", "preset", options=(("cpu", "CPU only"), ("balanced", "Balanced"), ("gpu_fast", "GPU fast"),
                                                    ("gpu_quality", "GPU quality (slow)")), tip='Sets the steps and checks below for a kind of machine. Each can still be changed afterwards.')  # not kept: see PRESETS


class Quality(Section):
    min_stars: int = S(3, "Stars at least", "int", "yours, else predicted; 0: any", ge=0, le=5, tip='Only images with at least these stars are enhanced: yours, else the predicted ones. 0 enhances any image.')
    min_aesthetic: float = S(0.0, "Aesthetic at least", "float", "0: any", ge=0, le=10, tip='Only images whose aesthetic score is at least this are enhanced. 0 enhances any image.')
    min_match: float = S(0.0, "Prompt match at least", "float", "0: any", ge=0, le=100, tip='Only images that match their prompt at least this much are enhanced. 0 enhances any image.')
    best_n: int = S(0, "Best of each batch", "int", "0: all that pass", ge=0, le=1000, tip='Only this many of the best images of each batch are enhanced. 0 enhances all that pass.')
    best_pct: int = S(0, "Top % of each batch", "int", "0: all that pass", ge=0, le=100, tip='Only this share of the best images of each batch is enhanced. 0 enhances all that pass.')


class AutoSteps(Section):
    face: Bool = S(True, "Face", "bool", tip='Redraws faces.')
    hands: Bool = S(False, "Hands", "bool", tip='Redraws hands.')
    people: Bool = S(False, "People", "bool", tip='Redraws each person.')
    textures: Bool = S(True, "Textures", "bool", tip='Redraws the whole picture larger for finer detail.')
    upscale: Bool = S(False, "Upscale", "bool", tip='Makes the result larger with an upscale model.')
    front: Bool = S(False, "Queue at the top", "bool", tip='Enhancement jobs go to the top of the queue instead of the end.')
    keep_original: Bool = S(False, "Keep the originals", "bool", "in the gallery", tip='The image before enhancement stays in the gallery. Off keeps it only as an artifact of the enhanced one.')


class AutoFace(Face):
    denoise: float = S(0.3, "Denoise", "float", ge=0.05, le=1, needs="steps.face", tip='How much of each face is drawn again. Low keeps the face and adds detail. High can change who it is.')
    add: Text = S("detailed eyes", "Add to prompt", "text", needs="steps.face", tip="Words added to the image's prompt while faces are redrawn.")


class AutoTextures(Textures):
    denoise: float = S(0.35, "Denoise", "float", ge=0.05, le=1, needs="steps.textures", tip='How much of the whole picture is drawn again. Low adds fine detail. High changes what it shows.')
    add: Text = S("", "Add to prompt", "text", needs="steps.textures", tip="Words added to the image's prompt while textures are redrawn.")
    scale: Scale = S(1.5, "Scale", "select", options=SCALES, needs="steps.textures", tip='The picture is redrawn this many times larger, then brought back to its size. Larger adds finer detail and takes longer.')


class AutoHands(Hands):
    denoise: float = S(0.4, "Denoise", "float", ge=0.05, le=1, needs="steps.hands", tip='How much of each hand is drawn again. Hands often need more than faces to fix their fingers.')
    add: Text = S("", "Add to prompt", "text", needs="steps.hands", tip="Words added to the image's prompt while hands are redrawn.")


class AutoPeople(People):
    denoise: float = S(0.3, "Denoise", "float", ge=0.05, le=1, needs="steps.people", tip='How much of each person is drawn again. Low adds detail. High can change their pose and clothes.')
    add: Text = S("", "Add to prompt", "text", needs="steps.people", tip="Words added to the image's prompt while people are redrawn.")


class Upscale(Section):
    model: str = S("", "Model", "upscaler", needs="steps.upscale", tip='The upscale model. Empty uses the best one installed. A plain resize uses none.')  # '': the best installed, '-': a plain resize
    scale: UpScale = S(2.0, "Scale", "select", options=UPSCALES, needs="steps.upscale", tip='How many times larger the result is.')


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


def _menu(v) -> list[str]:
    """Each entry once: its name, or -name for one that is not shown."""
    out: dict[str, str] = {}
    for x in _names(v):
        out.setdefault(x.removeprefix("-"), x)
    return [x for x in out.values() if len(x) <= 60][:100]


class ConvertMenu(Section):
    families: Annotated[list[str], BeforeValidator(_menu)] = S([], "Menu", "video_menu", tip="The model families a picture's Convert to video menu offers, in order. "
                                                               "Custom holds the workflows you saved that start from an image. A new family is added at the end.")


class Convert(Page):
    model_config = page("Convert to video", "play", "tools")
    menu: ConvertMenu = section(ConvertMenu, "")


class Reach(Section):
    level: Literal["local", "lan", "everywhere"] = S("local", "Reach", "choice",
                                                      options=(("local", "This machine only"), ("lan", "The local network"), ("everywhere", "Everywhere")), tip='Who can open ComfyShelf: only this machine, devices on your home network, or anyone with the address.')


class Guest(Section):  # a user with no password, for whoever reaches the page, when it is open to everywhere
    on: Bool = S(False, "Guest", "bool", "anyone reaching the page may use a shared space, without a password", tip='Anyone who opens ComfyShelf can use a shared space without a password, within the limits below.')
    max_waiting: int = S(3, "Jobs waiting at once", "int", ge=1, le=100, tip='How many jobs a guest can have waiting at the same time.')
    max_per_day: int = S(50, "Jobs per day", "int", ge=1, le=10000, tip='How many jobs a guest can queue in a day.')


class Access(Page):  # drawn by its own page (web/src/features/access), not the generic one
    model_config = page("Access", "lock", "none")
    where: Reach = section(Reach, "Where from")
    guest: Guest = section(Guest, "Guest")


class Push(Section):
    on: Bool = S(True, "Push services", "bool", "Delivered encrypted by Google, Apple or Mozilla", tip='Sends notifications to your phone or browser through the push service of Google, Apple or Mozilla. They are encrypted, so the service cannot read them.')


class Notify(Page):  # drawn by its own page (web/src/features/notify), not the generic one
    model_config = page("Notifications", "bell", "none")
    push: Push = section(Push, "Push")


def _keys(v) -> list[str]:
    """Each command once: its id, then the keys it answers to, apart by tabs (the id alone: none)."""
    out: dict[str, str] = {}
    for line in v if isinstance(v, list) else []:
        name, *keys = line.split("\t") if isinstance(line, str) else [""]
        if 0 < len(name) <= 200:
            out[name] = "\t".join([name, *dict.fromkeys(k for k in keys if 0 < len(k) <= 40)][:9])
    return list(out.values())[:1000]


class ShortcutKeys(Section):
    keys: Annotated[list[str], BeforeValidator(_keys)] = S([], "Keys", "shortcuts", tip="The keys you changed. Set them in the menu's Shortcuts window.")


class Shortcuts(Page):
    model_config = page("Shortcuts", "keyboard", "shortcuts")  # a window of its own (web/src/features/shortcuts)
    window: ShortcutKeys = section(ShortcutKeys, "")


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
    shortcuts: Shortcuts = Field(default_factory=Shortcuts)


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
USER = ("new_task.", "gallery.pages.", "gallery.prompts.", "gallery.similar.", "convert.", "shortcuts.")  # these belong to each user and affect only that user; every other setting is the system's (root's)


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
            "section": sf.title, "label": f.title, "kind": x["kind"], "hint": f.description or "", "tip": x.get("tip", ""),
            "default": _dump(default(path)), "options": x["options"], "needs": needs, "ask": x.get("ask", ""),
            "min": next((m.ge for m in f.metadata if isinstance(m, Ge)), None), "max": next((m.le for m in f.metadata if isinstance(m, Le)), None),
            "value": preset_in_use(path) if x["kind"] == "preset" else shown(path, mine(path)),
            "set": bool(get(path)) if x["kind"] == "secret" else None, "own": own(path),
        })
    return out
