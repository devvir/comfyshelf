"""The API's answers: jobs, workers, settings."""
from __future__ import annotations

from typing import Any

from ._base import Out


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
    all: list[str] = []   # every job stopped (one for each engine that was running one), in the order they are back in line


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
    kind: str  # loop, process, connection, or a worker's own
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
    place: str  # settings, tools (a tool shows its page), or a window of its own (shortcuts)
    section: str
    label: str
    kind: str
    hint: str
    tip: str = ""  # what it does, shown on its label
    default: Any
    options: list[Any]
    needs: str
    ask: str = ""  # turning it on does this: asked first
    min: float | None
    max: float | None
    value: Any                      # a secret's: always "" (never sent back)
    set: bool | None = None         # a secret: whether it has a value
    own: bool = False               # each user's own (prefs.USER): every user sees and sets it; the rest is root's


class PrefValue(Out):
    value: Any
    set: bool | None = None  # a secret: whether it has a value (its value is never sent back)
