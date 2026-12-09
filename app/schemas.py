"""What each route answers: the API's contract. The frontend's types are generated from it (web: npm run api),
so the page and the server can't drift apart unnoticed.

With COMFYSHELF_STRICT_API=1 (the tests, and the generated types) a key a route sends without declaring it
is an error; otherwise it passes through, so a slip never breaks the running app."""
from __future__ import annotations

import os
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

STRICT = os.environ.get("COMFYSHELF_STRICT_API") == "1"
Json = dict[str, Any]


class Out(BaseModel):
    model_config = ConfigDict(extra="forbid" if STRICT else "allow")


class Ok(Out):
    ok: bool


# ---------------------------------------------------------------- images
class Lora(Out):
    name: str
    alias: str | None = None
    strength: float | None = None


class AttrValue(Out):
    value: Any
    own: bool = False             # its own, over its prompt's (an attribute set on the prompt)


class Card(Out):
    """An image as the gallery lists it."""
    trashed: float | None = None  # when it was deleted (in the trash)
    attrs: dict[str, AttrValue] = {}  # the values of attributes people give (app/attributes), by attribute id
    id: int
    v: str
    thumb: str
    file: str
    path: str
    width: int | None
    height: int | None
    model: str | None
    model_alias: str | None
    loras: list[Lora]
    seed: int | None
    steps: int | None
    cfg: float | None
    sampler: str | None
    scheduler: str | None
    prompt_hash: str | None
    prompt_alias: str | None
    has_meta: int
    parse_error: str | None
    stars: int
    auto: int | None
    auto_state: str | None
    family: str | None
    family_label: str | None
    collection: str = "default"  # where it lives (its own, else its prompt's)
    tags: list[str] = []         # its own, else its prompt's
    own_collection: bool = False
    own_tags: bool = False
    making: str | None = None    # being made: its job's id (no file yet)


class LabelCount(Out):
    name: str
    n: int
    last: float | None = None


class Labels(Out):
    tags: list[LabelCount]         # newest use first
    collections: list[LabelCount]


class ImageDetail(Card):
    """One image with everything (the side panel)."""
    positive: str | None
    positive_g: str | None
    positive_l: str | None
    negative: str | None
    sha256: str
    size: int
    full_path: str
    denoise: float | None
    made_at: float | None
    aesthetic: float | None
    match: float | None
    auto_reason: str | None
    graph_nodes: int
    guidance: float | None = None
    shift: float | None = None
    target: str | None = None


class ImagesPage(Out):
    total: int
    items: list[Card]


class ImagesStill(Out):
    items: list[Card]        # the cards asked for, as they are now
    out: list[int]           # those no longer matching the filters


class ImageIds(Out):
    ids: list[int]
    usable: int


class Rated(Out):
    rated: int
    stars: int


class Deleted(Out):
    trashed: int
    already_gone: int
    changed: int
    read_only: int  # in a read-only folder (images made before): kept
    trash: str


class Restored(Out):
    restored: int
    gone: int  # the file was no longer in the trash: forgotten


class Destroyed(Out):
    destroyed: int


# ---------------------------------------------------------------- the sidebar
class PromptItem(Out):
    value: str
    alias: str | None = None
    label: str | None
    count: int
    members: int | None = None
    hashes: list[str] | None = None
    text: str | None = None
    negative: str | None = None
    category: bool | None = None
    children: list[PromptItem] | None = None
    exact: bool | None = None


class FacetItem(Out):
    value: str | int | float
    count: int
    label: str | None = None


class Facet(Out):
    items: list[FacetItem]
    total: int


class PromptFacet(Out):
    items: list[PromptItem]
    total: int


class SearchFacet(Out):
    """A filter's "show all" list: prompts, or plain values."""
    items: list[PromptItem | FacetItem]
    total: int


class Counts(Out):
    total: int
    with_meta: int
    missing: int
    trash: int = 0


class ScoreCounts(Out):
    done: int
    of: int
    status: str


class Facets(Out):
    values: dict[str, SearchFacet]  # per attribute with values (its key): the few the sidebar shows, and the picked ones
    unnamed: int
    aliases: list[str]
    counts: Counts
    scores: ScoreCounts


class NavPrompt(Out):
    hash: str
    count: int
    span: int
    alias: str | None


# ---------------------------------------------------------------- jobs, workers, settings
class ScanResult(Out):
    adopted: int = 0  # files found in the trash folder, taken in as trashed images
    files: int
    unchanged: int
    new: int
    moved: int
    copies: int
    changed: int
    missing: int
    errors: int
    seconds: float


class PlannedMove(Out):
    src: str
    dst: str


class MoveResult(Out):
    planned: int
    moved: int
    missing: int
    failed: int
    dry_run: bool
    batch: str | None = None
    empty_dirs_removed: int = 0
    plan_preview: list[PlannedMove] | None = None


class ScanMoveResult(Out):
    scan: ScanResult
    move: MoveResult | None = None  # the watch files only when something arrived


class Paused(Out):
    paused: bool


class Cleared(Out):
    cleared: int


class Stopped(Out):
    stopped: str | None   # the job stopped (None: nothing was running)
    requeued: str | None  # its id back in the queue


class JobState(Out):
    name: str | None
    auto: bool
    running: bool
    started: float | None
    finished: float | None
    done: int
    total: int
    error: str | None
    log: list[str]
    result: ScanResult | MoveResult | ScanMoveResult | None


class JobStarted(Out):
    started: str
    dry_run: bool


class WorkerState(Out):
    name: str
    kind: Literal["loop", "process", "connection"]
    alive: bool
    error: str | None
    rounds: int | None = None
    last: float | None = None
    pid: int | None = None
    enabled: bool | None = None
    restarts: int | None = None
    connected: bool | None = None


class Pref(Out):
    key: str
    group: str
    icon: str
    place: str  # settings, or tools (a tool shows its page)
    section: str
    label: str
    kind: str
    hint: str
    default: Any
    options: list[Any]
    needs: str
    ask: str = ""  # turning it on does this: asked first
    min: float | None
    max: float | None
    value: Any                      # a secret's: always "" (never sent back)
    set: bool | None = None         # a secret: whether it has a value


class PrefValue(Out):
    value: Any
    set: bool | None = None  # a secret: whether it has a value (its value is never sent back)


# ---------------------------------------------------------------- ComfyUI tasks
class Progress(Out):
    value: int
    max: int


class LiveProgress(Out):
    prompt_id: str
    node: str | None
    node_title: str | None = None
    value: int
    max: int
    elapsed: float
    sec_per_step: float | None
    left: float | None
    frame: int | None


class Task(Out):
    """A ComfyUI job's settings, as far as its graph tells (none: not a workflow we understand)."""
    nodes: int | None = None
    model: str | None = None
    loras: list[Lora] | None = None
    seed: int | None = None
    steps: int | None = None
    cfg: float | None = None
    sampler: str | None = None
    scheduler: str | None = None
    denoise: float | None = None
    guidance: float | None = None
    shift: float | None = None
    family: str | None = None
    family_label: str | None = None
    size: str | None = None
    prompt_hash: str | None = None
    prompt_alias: str | None = None
    positive: str | None = None


class TaskDetail(Task):
    """The side panel's view of a ComfyUI job."""
    negative: str | None = None
    state: str | None = None        # waiting | running | done | failed | cancelled
    stars: int | None = None        # given to its image when it arrives
    image_id: int | None = None     # its image, once it has arrived


class LiveTask(Task):
    prompt_id: str
    running: bool
    ours: bool
    elapsed: float


class Live(Out):
    connected: bool
    progress: LiveProgress | None


class ComfyStatus(Out):
    ok: bool
    url: str
    error: str | None
    starting: bool = False  # not answering because still starting up
    running: int
    pending: int
    running_id: str | None
    ours: int
    finished_now: int
    failed_24h: int
    task: LiveTask | None
    live: Live | None
    elsewhere: bool = False  # the engine is working for another space: nothing of it shows here


class ComfyOptions(Out):
    checkpoints: list[str]
    samplers: list[str]
    schedulers: list[str]
    loras: list[str]
    upscalers: list[str]


class ComfyConn(Out):
    ok: bool
    error: str | None
    starting: bool = False
    url: str


# ---------------------------------------------------------------- the queue
class QueueJob(Task):
    id: str
    space: str | None = None     # which space it belongs to (users.py); another's: that is all that shows of it
    other: bool | None = None    # another space's job (shown for its place in line, nothing else)
    number: float | None = None
    state: str | None = None
    ours: bool | None = None
    source: str | None = None
    estimate: float | None = None
    pos: int | None = None
    group: str | None = None
    dup_of: str | None = None
    made: int | None = None
    starts: float | None = None
    elapsed: float | None = None
    progress: Progress | None = None
    left: float | None = None
    status: str | None = None
    error: str | None = None
    seconds: float | None = None
    finished: float | None = None


class QueueGroup(Out):
    key: str
    count: int
    ids: list[str]
    seconds: float | None


class QueueData(Out):
    running: QueueJob | None
    pending: list[QueueJob]
    ids: list[str]
    total: int
    shown: int
    offset: int
    limit: int
    groups: list[QueueGroup]
    dups: list[str]
    repeats: int
    finished: list[QueueJob]
    done_at: float | None
    unknown: int
    now: float
    paused: bool


class Moved(Out):
    moved: int
    skipped: int


class Cancelled(Out):
    cancelled: int


class Named(Out):
    prompts: int
    alias: str | None


# ---------------------------------------------------------------- New task
class GenSetting(Out):
    key: str
    label: str
    type: Literal["select", "int", "float"]
    value: Any
    options: list[str] | None = None


class GenLora(Out):
    key: str
    label: str
    on: bool
    file: str | None


class ModelFileChoice(Out):
    file: str
    label: str


class ModelGroup(Out):
    key: str
    family: str
    label: str
    files: list[ModelFileChoice]


class WorkflowChoice(Out):
    name: str
    error: str | None


class MissingFile(Out):
    file: str
    kind: str | None = None
    url: str | None = None
    folder: str | None = None


class GenPrompt(Out):
    kind: Literal["gl", "text"]
    editable: bool
    negative_used: bool
    positive: str
    g: str
    l: str
    negative: str
    hash: str


class GenTemplate(Out):
    image_id: int | None
    thumb: str | None
    task_id: str | None
    source_family: str
    family: str
    family_label: str
    model: str
    models: list[ModelGroup]
    workflow: str
    workflows: list[WorkflowChoice]
    missing: list[MissingFile]
    problem: str | None
    warning: str | None
    prompt: GenPrompt
    size: list[int]  # width, height
    resizable: bool
    settings: list[GenSetting]
    loras: list[GenLora]
    seed: int | None
    seedable: bool
    comfy: ComfyConn
    attributes: dict[str, Any] = {}  # what its new images take from it, by attribute id (unless changed)


class GenPlan(Out):
    send: int
    seeds: list[int]
    exist: int
    exist_seeds: list[int]
    queued: int
    edits: list[str]
    images: int | None = None
    failed: int | None = None
    reasons: list[str] | None = None


class GenResult(Out):
    sent: int
    skipped_existing: int
    skipped_queued: int
    not_sent: int
    prompt_ids: list[str]
    error: str | None
    failed: int | None = None
    reasons: list[str] | None = None


# ---------------------------------------------------------------- Enhance
class Missing(Out):
    name: str
    url: str
    where: str
    optional: str | None = None


class EnhanceStep(Out):
    step: Literal["face", "hands", "people", "textures", "upscale"]
    label: str
    denoise: float | None = None  # none: a step without sampling (upscale)
    add: str | None = None
    scale: float | None = None
    upscaler: str | None = None   # '': the best installed, '-': a plain resize
    scales: list[float] | None = None
    detectors: list[str] | None = None
    upscalers: list[str] | None = None


class PrefLora(Out):
    name: str
    strength: float


class EnhanceSampling(Out):  # each one set, or none: each image's own
    sampler_name: str | None
    scheduler: str | None
    steps: int | None
    cfg: float | None


class EnhanceInfo(Out):
    kind: Literal["face", "hands", "people", "textures", "upscale", "all"]
    label: str
    upscale: EnhanceStep | None   # upscaling offered on top (none: the enhancement is the upscaling)
    samplers: list[str]
    schedulers: list[str]
    image_id: int
    thumb: str
    size: list[int]  # width, height
    seed: int | None
    steps: list[EnhanceStep]
    missing: list[Missing]
    problem: str | None
    comfy: ComfyConn
    model: str
    models: list[str]
    loras: list[PrefLora]
    sampling: EnhanceSampling


class EnhanceItem(Out):
    id: int
    status: str
    prompt_id: str | None
    reason: str | None


class EnhanceResult(Out):
    sent: int
    exists: int
    queued: int
    failed: int
    reasons: list[str]
    error: str | None
    not_sent: int
    items: list[EnhanceItem]


class AutoFailed(Out):
    stars: int
    aesthetic: int
    match: int


class AutoPreview(Out):
    of: int
    passed: int
    failed: AutoFailed
    unscored: int


class AutoSent(Out):
    sent: int


# ---------------------------------------------------------------- models, workflows, names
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


# ---------------------------------------------------------------- the canvas
class CanvasWidget(Out):
    """A widget ComfyUI's page makes for a node, in the order workflow files keep their values."""
    name: str
    input: str | None
    prompt: bool
    control_of: str | None = None
    default: str | None = None
    page: str | None = None  # made by the page's own code (its kind: load3D, webcam...), not from the definition


class CanvasNodes(Out):
    nodes: dict[str, Json]  # each node's definition, as ComfyUI gives it (GET /object_info)
    widgets: dict[str, list[CanvasWidget]]


class CanvasStarted(Out):
    prompt_id: str
    unused: list[str] = []   # nodes wired to no output: left out of the job (their titles)


class CanvasError(Out):
    node: str
    type: str | None
    message: str | None


class CanvasUploaded(Out):
    name: str


class CanvasRun(Out):
    done: list[str]
    node: str | None
    outputs: dict[str, Json]
    error: CanvasError | None
    finished: bool
    progress: Progress | None
    cancelled: bool = False  # taken out of the queue before it ran


# ---------------------------------------------------------------- the Manager
class EnginePack(Out):
    url: str
    commit: str
    dir: str
    notes: list[str]
    loaded: bool  # the running engine has nodes from it


class Pending(Out):
    known: bool                       # what the engine was built from is known
    comfyui: list[str | None] | None  # [built, set] when they differ
    added: list[str]
    removed: list[str]
    changed: list[str]


class Running(Out):
    up: bool
    version: str | None
    dirs: list[str]


class EngineState(Out):
    comfyui: str | None
    packs: list[EnginePack]
    pending: Pending
    running: Running
    local: list[str] = []  # your own packs: folders in custom_nodes/ (built in at the next build)


class CatalogPack(Out):
    url: str
    title: str
    author: str
    description: str
    added: bool


class PackRef(Out):
    url: str
    title: str
    stars: int = 0


class BuildState(Out):
    running: bool
    ok: bool | None
    started: float | None
    finished: float | None
    step: str | None
    task: str | None = None
    log: list[str]


class ProfileOut(Out):
    id: int
    name: str
    own: bool                # a user's own space (the signed-in user's, or, for root, someone's)
    owner: str | None        # whose, when a user's own
    users: list[str] = []    # who may use it, when shared (root sees this)


class UserOut(Out):
    id: int
    name: str
    role: str                # root | user | guest
    disabled: bool
    must_set: bool           # still on the password root gave them
    can_download: bool = False  # may download models (root always, the guest never)
    profiles: list[str]      # the shared spaces given to them


class Access(Out):
    protected: bool          # root has a password: the page asks who you are
    signed_in: bool          # this browser may use the page
    asked: bool              # the first visit asked whether to set one
    level: str               # local | lan | everywhere
    guest: bool              # the guest may sign in (on, and the page open to everywhere)
    user: UserOut | None     # who is signed in
    profile: ProfileOut | None  # the space they are in
    profiles: list[ProfileOut]  # the spaces they may switch to (one: no switching shown)
    can_add: bool            # may put images in this space (not root in another user's own)


class Reach(Out):
    level: str               # local | lan | everywhere
    address: str | None      # how other devices reach the page, when they may (this machine's name)
    applying: bool           # the page's address is being changed
    public: str | None = None  # the page's address from outside, when a tunnel to it runs on this machine (ngrok)
    port: str = "8865"       # the page's port (for a tunnel or a router to point at)


class NewUser(Out):
    user: UserOut
    password: str            # the one-time password root gives them; shown once


class QueueCheck(Out):
    comfyui: int          # jobs waiting in that ComfyUI's own queue
    manager: bool         # it has the Queue Manager extension
    manager_pending: int  # jobs the Queue Manager holds
    running: bool


class QueueImport(Out):
    running: bool
    done: int
    total: int
    added: int
    skipped: int
    failed: int          # refused by the engine
    lacking: int         # need node types the engine lacks (not sent)
    reasons: dict[str, int]  # why the engine refused jobs: how many each
    missing: dict[str, int]  # node types the engine lacks: how many jobs need each (those weren't sent)
    error: str | None
    waiting: bool = False      # the engine is starting: waited for
    url: str | None = None     # where the jobs come from (the page continues after a reload)
    source: str | None = None  # comfyui or manager


class ImportOffer(Out):
    offer: bool          # ask whether to bring one in
    folders: list[str]   # the installs found (a running one first)


class ImportCheck(Out):
    comfyui: bool
    models: str  # link (the same disk: no space used twice), copy (another disk), none
    models_size: str | None = None
    models_files: int | None = None
    images: str
    images_size: str | None = None
    images_files: int | None = None
    free: str | None = None
    workflows: int = 0
    packs: int = 0
    done: bool = False  # this install was brought in already


class ImportIn(BaseModel):
    folder: str


class CatalogModel(Out):
    name: str
    type: str
    base: str
    filename: str
    url: str
    size: str
    description: str
    folder: str
    source: str = ""
    page: str = ""
    downloads: int = 0


class ModelSearch(Out):
    found: list[CatalogModel]
    failed: dict[str, str]  # a source that couldn't answer: why
    labels: dict[str, str]  # each source's name


class ModelDownload(Out):
    id: str
    url: str
    folder: str
    filename: str
    total: int
    done: int
    state: str
    error: str | None
    started: float


class EngineLog(Out):
    text: str


# ---------------------------------------------------------------- the Explorer (app/explore)
class ExploreChoice(Out):
    value: str
    label: str


class ExploreSite(Out):
    id: str
    label: str
    types: list[ExploreChoice]
    sorts: list[ExploreChoice]
    periods: list[ExploreChoice]
    bases: list[str]
    examples: bool           # it has pictures people made with a version
    identify: bool = False   # it knows the models here by asking a site (root starts that)


class ExploreOptions(Out):
    sites: list[ExploreSite]
    adult: bool              # adult content is shown (a setting, root's)
    can_download: bool       # this user may download models
    can_identify: bool = False  # this user may have the models here identified (root)


class ExploreCard(Out):
    source: str
    id: str
    name: str
    type: str
    base: str
    creator: str
    downloads: int
    likes: int
    preview: str | None      # a picture's address at the site, or none (the card shows the name)
    adult: bool
    page: str                # the model's page at the site
    version: str | None = None  # a model that is here: the version it is
    note: str | None = None     # and what to know about it: "Update", "Not at Civitai"
    file: str | None = None     # and its file in the models folder


class ExploreProgress(Out):
    """Identifying the models here: reading each file, asking the site."""
    running: bool
    done: int
    total: int
    current: str
    error: str | None
    found: int


class ExplorePage(Out):
    items: list[ExploreCard]
    next: str | None         # where to go on (given back as `after`), or the end


class ExploreMeta(Out):
    prompt: str | None = None
    negative: str | None = None
    sampler: str | None = None
    steps: int | str | None = None
    cfg: float | str | None = None
    seed: int | str | None = None
    size: str | None = None
    model: str | None = None
    workflow: dict[str, Any] | None = None  # the ComfyUI workflow, where the site kept it


class ExplorePicture(Out):
    url: str
    thumb: str | None
    width: int | None
    height: int | None
    adult: bool
    meta: ExploreMeta | None  # how it was made, when its maker shared it


class PictureCanvas(Out):
    workflow: dict[str, Any]
    full: bool  # false: made from the prompt and settings only


class ExploreFile(Out):
    name: str
    size: int
    url: str
    kind: str
    primary: bool
    format: str
    sha256: str
    folder: str               # where it would go in the models folder
    installed: str | None     # the folder it is in already, by name
    path: str | None = None


class ExploreVersion(Out):
    id: str
    name: str
    base: str
    words: list[str]          # its trigger words
    published: str | None
    files: list[ExploreFile]
    pictures: list[ExplorePicture]


class ExploreModel(ExploreCard):
    description: str
    tags: list[str]
    gated: bool               # the site asks for an account that accepted its terms (a token in the settings)
    versions: list[ExploreVersion]


# ---------------------------------------------------------------- image attributes (app/attributes)
class AttributeShow(Out):
    sidebar: int | None
    menu: int | None
    panel: bool
    card: bool
    create: bool
    axis: bool


class AttributeParam(Out):
    name: str
    default: Any
    narrows: bool


class Attribute(Out):
    id: str
    key: str                 # its key in a filter's address
    label: str
    type: str
    origin: Literal["generation", "system", "user"]
    module: str
    many: bool
    on_prompt: bool
    role: str | None
    required: bool = False   # cannot be switched off on its own
    options: dict[str, Any]
    param: str
    show: AttributeShow
    filter: bool             # it narrows the gallery
    picks: bool              # its filter's picked values are a list under key in the address
    values: bool             # its values are listed (/api/facets), with their counts
    settable: bool           # people can give it (PUT /api/attributes/{id}/values)
    custom: bool = False     # root defined it (Settings), not a module
    params: list[AttributeParam]  # the other values its filter reads from the address


class AttributeType(Out):
    id: str
    label: str
    value: Literal["text", "number", "date", "flag"]
    ranged: bool
    needs: list[str]


class ModuleAttribute(Out):
    id: str
    label: str
    enabled: bool            # root may switch a single attribute off for everyone
    required: bool           # cannot be switched off on its own


class AttributeModule(Out):
    id: str
    label: str
    builtin: bool
    required: bool           # cannot be switched off
    enabled: bool
    attributes: list[ModuleAttribute]
    installed: bool = False  # root installed it (a .zip): it can be removed
    version: str = ""
    page: str | None = None  # its page code (types' and attributes' look), loaded by the page


class Attributes(Out):
    attributes: list[Attribute]
    types: list[AttributeType]
    definable: list[str]     # the types root may define attributes of
    modules: list[AttributeModule]


class Defined(Out):
    id: str


class NotifyEvent(Out):
    id: str
    label: str
    on: bool


class NotifyDevice(Out):
    id: int
    name: str
    endpoint: str            # its address at its push service: the page tells which one is this device
    at: float | None
    last_ok: float | None    # the last notification delivered


class NotifyState(Out):
    key: str                 # the install's public key (PushManager.subscribe's applicationServerKey)
    allowed: bool            # root allows notifications through push services
    events: list[NotifyEvent]
    devices: list[NotifyDevice]


class NotifyTest(Out):
    devices: int


class Tailscale(Out):
    state: Literal["off", "starting", "login", "no-https", "running", "unavailable"]
    login: str | None = None     # the link that signs this machine in to Tailscale
    address: str | None = None   # the page's https address on the tailnet


class GenCommon(Out):
    """A batch's images: each field's value when they all have the same, None where they differ."""
    images: int
    model: str | None
    seed: int | None
    size: list[int] | None
    prompt: dict[str, str | None]       # positive, g, l, negative
    settings: dict[str, Any]            # by key: the value, or None
    loras: dict[str, bool | None]
    attributes: dict[str, Any] = {}     # by id: what all take from their own (None: it varies); left out when none has one


class SharedAttrs(Out):
    n: int                              # how many jobs or prompts
    attrs: dict[str, dict[str, Any]]    # by attribute: {value (what all have), mixed (they differ)}
