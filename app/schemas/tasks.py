"""The API's answers: ComfyUI tasks."""
from __future__ import annotations

from ._base import Out
from .images import Fact, Lora


class Progress(Out):
    value: int
    max: int


class LiveProgress(Out):
    prompt_id: str
    node: str | None
    node_title: str | None = None
    stage: str | None = None   # what the node is doing, in a word or two (VAE decode, Sampling...), else its title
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


class InspectCheck(Out):
    id: str
    label: str
    model: str | None = None      # the model it runs with, by its name
    state: str                    # waiting | running | done
    verdict: str | None = None    # once done: clean | flagged | skipped | failed
    said: str | None = None       # once done: what it said (why it could not look, when it failed)
    flaws: list[str] = []
    options: list[list[str]] = [] # its settings in this job: [label, value]


class InspectImage(Out):
    id: int | None = None         # the image in the gallery (None: no longer there)
    name: str | None = None
    thumb: str | None = None
    width: int | None = None
    height: int | None = None
    duration: float | None = None
    checks: list[InspectCheck] = []


class InspectJob(Out):
    rule: str | None = None       # any | all: when an image is flagged (None: the job is over, and no longer says)
    images: list[InspectImage] = []
    more: int = 0                 # images of the job not listed


class TaskDetail(Task):
    """The side panel's view of a ComfyUI job."""
    negative: str | None = None
    facts: list[Fact] = []          # what else was chosen for it, in groups (app/facts.py)
    state: str | None = None        # waiting | running | done | failed | cancelled
    image_id: int | None = None     # its image: a row of the gallery from the moment the job is queued, generated or not
    task: str | None = None         # what it does (Inspect, Extend...)
    inspect: InspectJob | None = None  # an Inspect job: the images it looks at, and each one's checkers (app/inspection/jobs.py detail)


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
    running_id: str | None  # the job running (several engines: the first of running_ids)
    running_ids: list[str] = []  # every job running that the request may see, the one started first first
    adding: int = 0  # files asked for whose jobs are still being added to the queue (app/orders)
    ours: int
    finished_now: int
    failed_24h: int
    held: str | None = None  # why no job starts, in a sentence, when nobody paused the queue (no room on a disk)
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
