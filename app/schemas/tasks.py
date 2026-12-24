"""The API's answers: ComfyUI tasks."""
from __future__ import annotations

from ._base import Out
from .images import Lora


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


class TaskDetail(Task):
    """The side panel's view of a ComfyUI job."""
    negative: str | None = None
    state: str | None = None        # waiting | running | done | failed | cancelled
    image_id: int | None = None     # its image: a row of the gallery from the moment the job is queued, generated or not
    task: str | None = None         # what it does (Inspect, Extend...)
    about: list[list[str]] = []     # a job that makes nothing: what it is about, as [label, value] rows (Inspect: its images, its checkers)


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
