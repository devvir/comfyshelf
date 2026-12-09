"""The API's answers: the queue."""
from __future__ import annotations

from ._base import Out
from .tasks import Progress, Task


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
