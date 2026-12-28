"""The API's answers: New task."""
from __future__ import annotations

from typing import Any, Literal

from ._base import Out
from .enhance import Missing
from .tasks import ComfyConn


class GenSetting(Out):
    key: str
    label: str
    type: Literal["select", "int", "float", "text"]
    value: Any
    options: list[str] | None = None
    of_pass: int | None = None  # a pass of a split schedule (1, 2...): the setting is that pass's alone
    prompt: str | None = None  # text: the words of one of the workflow's other prompts, by its name
    role: Literal["positive", "negative"] | None = None


class GenLora(Out):
    name: str
    strength: float
    clip: float | None  # None: this loader changes the model only
    needed: bool = False  # the workflow is built on it: shown locked


class GenLoraSuggested(Out):
    label: str
    file: str | None  # your file for it; None: not downloaded
    strength: float


class ModelFileChoice(Out):
    file: str
    label: str


class ModelGroup(Out):
    key: str
    family: str
    label: str
    files: list[ModelFileChoice]
    start: str  # the model to begin with when the family is picked: its default, else the first


class WorkflowChoice(Out):
    name: str
    error: str | None
    label: str | None = None  # how it is named, where the name says nothing (a template: its title)
    custom: bool = False      # one of the user's own saved workflows


class MissingFile(Out):
    file: str
    kind: str | None = None
    url: str | None = None
    folder: str | None = None
    node: str | None = None   # where the workflow names it (shelf.fix_file: another file of yours in its place)
    key: str | None = None
    have: list[str] = []      # the files of that kind the engine has


class GenPrompt(Out):
    kind: Literal["gl", "text"]
    editable: bool
    wordless: bool = False  # the workflow takes no words: a picture says what to make
    negative_used: bool
    positive: str
    g: str
    l: str
    negative: str
    hash: str
    from_image: str = ""        # the image's own words (Start from: The image's prompt)
    starts_empty: bool = False  # tags written for another kind of model: the field starts empty, these shown under it


class PartsChoice(Out):  # a template made in as many parts as chosen (a long video): its workflow name says how many
    value: int
    default: int  # the template's own
    min: int
    max: int
    first: int   # frames of the first part
    step: int    # frames each further part adds
    fps: int
    written: bool = False  # the prompt is written in parts, a numbered one for each (app/prompt_parts)


class VideoLength(Out):  # a template with another way to a longer video: in one go, or in parts
    way: Literal["one_go", "parts"]  # this template's
    one_go: str    # each way's template, by its workflow name
    parts: str
    most: float    # seconds one go is good for: longer, and the window goes over to parts
    in_parts: PartsChoice


class GenTemplate(Out):
    archived: list[str] = []  # model files it would load from the model archive (slower this time, restored after)
    image_id: int | None
    thumb: str | None
    task_id: str | None
    origin: str = ""  # the workflow the window first opened with: sent back with each change (keeps kind and family)
    kind: str = "t2i"  # what the workflow makes from what: t2i, i2i, t2v, i2v, v2v
    kind_label: str = ""
    sound: bool = False  # the workflow takes a sound file (a voice, a song): the window asks for one
    source_family: str
    source_video: bool = False  # the image it opened from is a video
    family: str
    family_label: str
    model: str
    models: list[ModelGroup]
    workflow: str
    workflows: list[WorkflowChoice]
    missing: list[MissingFile]
    nodes: list[Missing] = []  # nodes the engine lacks: the engine's update, or the pack to install (nodes_needed.py)
    can_enhance: bool = False               # Then enhance is offered: the workflow makes its picture from text
    enhance_needs: dict[str, list[Missing]] = {}  # what each step lacks on this engine (Download, Install)
    enhance_scale: dict[str, float] = {}    # how much a step enlarges the picture (Textures, Upscale), as gear > Enhance sets it
    enhanced_as: list[str] = []             # the steps the source image was enhanced with: As the image was
    problem: str | None
    warning: str | None
    parts: PartsChoice | None = None
    length: VideoLength | None = None
    prompt: GenPrompt
    size: list[int]  # width, height
    resizable: bool
    settings: list[GenSetting]
    passes: int = 1  # a schedule split in passes (Wan 2.2's high and low noise): how many
    prompt_label: str | None = None  # the prompt's own name, when it is a plain text the workflow writes its prompts from ("Your words")
    prompt_names: list[str] = []  # more than one prompt: their names, the main one's first (the others' words: settings of type text)
    loras: list[GenLora]
    lora_names: list[str]  # every LoRA the engine has
    lora_suggested: list[GenLoraSuggested]  # the family's own speed and quality LoRAs
    lora_clip: bool  # a LoRA can change the text encoder too in this workflow
    seed: int | None
    seedable: bool
    comfy: ComfyConn
    attributes: dict[str, Any] = {}  # what its new images take from it, by attribute id (unless changed)


class PromptNow(Out):
    attrs: dict[str, Any]  # its values of the attributes set on the prompt (collection, tags...)
    images: int            # its images (in the trash and queued too)


class MemoryNote(Out):
    """What a job will ask of this machine, said before it is queued (forecast.py)."""
    text: str
    use: dict[str, str] = {}  # a model file it loads -> the version of the same model here that takes less
    short: bool = True        # there is less than it needs: it may fail. Else it only runs alone


class Planned(Out):
    """What Queue would do, for the windows that only need to know what it asks of the machine."""
    memory: MemoryNote | None = None
    pieces: int | None = None  # a long video: how many pieces it is made in, each a job (segments.py)


class GenPlan(Out):
    send: int
    seeds: list[int]
    exist: int          # made already, in the library
    exist_seeds: list[int]
    trashed: int        # made already, in the trash
    queued: int
    edits: list[str]
    images: int | None = None
    failed: int | None = None
    reasons: list[str] | None = None
    prompt_now: PromptNow | None = None  # the edited prompt is another one already, with values of its own
    memory: MemoryNote | None = None  # what the jobs will ask of this machine, when that is worth knowing first (forecast.py)
