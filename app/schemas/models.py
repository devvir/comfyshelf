"""The API's answers: models, workflows, names."""
from __future__ import annotations

from ._base import Out


class ModelFile(Out):
    file: str
    short: str
    alias: str
    note: str
    kind: str | None = None
    loader: str | None = None
    family: str | None = None
    source: str | None = None
    images: int | None = None
    used_by: list[str] | None = None
    words: list[str] | None = None  # a LoRA's trigger words, once its file was identified (Explore > Installed)
    rel: str | None = None          # its file under the models folder (checkpoints/SDXL/x.safetensors): what the archive moves
    size: int | None = None         # bytes
    last_used: float | None = None  # when it last made an image (None: never, as far as the images tell)
    folder: int | None = None       # the main it is in: 1 the built-in folder, 2 or 3 (None: only in the store)
    kept: bool = False              # Always keep: never pushed out of a full main
    archived: bool = False          # the store (archive or backup folder) has a copy
    stored_at: float | None = None  # only the store has it (folder None): since when
    versions: bool = False          # a text encoder or VAE with other versions or remixes on disk (encoders.py)
    chosen: bool = False            # the one used wherever a workflow names another of its versions
    makes: list[str] = []           # what it makes: t2i, i2i, t2v, i2v, v2v (app/traits)
    makes_source: str | None = None  # how that was told: set / template / name / family
    default_for: list[str] = []  # the kinds it is used by default for, in its family (defaults.py)
    can_default: bool = False    # it can be: its family is known, and it is no low-noise half of a pair
    cost: str | None = None         # what it takes of a card's memory and of the machine's (costs.py), in words
    heavy: bool = False             # more than this machine has
    complete: bool | None = None    # False: shorter than its own header says (a download or copy cut short); None: cannot tell


class FamilyFiles(Out):
    key: str
    family: str
    label: str
    files: list[ModelFile]


class KindFiles(Out):
    kind: str
    label: str
    files: list[ModelFile]


class Models(Out):
    denoisers: list[FamilyFiles]
    loras: list[FamilyFiles]
    others: list[KindFiles]
    families: list[tuple[str, str]]
    makes: dict[str, list[str]] = {}  # the families whose models make more than one kind: those kinds (a model's choice)
    kind_labels: dict[str, str] = {}  # t2i: Text to image...
    unmoved: list[str] = []  # models left outside their family's folder: a different file of that name is there


class WorkflowMissing(Out):
    kind: str
    file: str
    url: str | None
    folder: str | None
    node: str
    key: str
    have: list[str]


class ShelfWorkflow(Out):
    name: str
    path: str
    error: str | None
    kind: str | None
    models: int
    missing: list[WorkflowMissing]


class FamilyLora(Out):
    key: str
    label: str
    wanted: str
    file: str | None
    url: str | None
    have: list[str]


class GetModel(Out):
    file: str
    folder: str
    url: str | None


class FamilyWorkflows(Out):
    family: str
    label: str
    note: str
    models: int
    workflows: list[ShelfWorkflow] | None = None
    loras: list[FamilyLora] | None = None
    ready: bool | None = None
    attention: bool | None = None
    recipes: list[str] | None = None
    get: GetModel | None = None


class WorkflowsOverview(Out):
    families: list[FamilyWorkflows]
    folder: str | None


class WorkflowFile(Out):
    path: str
    family: str | None
    label: str | None
    error: str | None


class Shelved(Out):
    name: str


class PromptRow(Out):
    hash: str
    short: str
    alias: str | None
    text: str | None
    negative: str | None
    count: int
    note: str


class PromptAlias(Out):
    hash: str
    alias: str | None


class PromptsNamed(Out):
    updated: int
    alias: str | None


class CategoryRenamed(Out):
    aliases: int
    category: str | None


class AliasRow(Out):
    kind: str
    name: str
    alias: str


class Note(Out):
    kind: str
    name: str
    note: str
