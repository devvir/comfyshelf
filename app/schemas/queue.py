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
    task: str | None = None      # what it does: Extend, Redraw, Enhance · Face, Image to video, Canvas...
    estimate: float | None = None
    pos: int | None = None
    group: str | None = None
    dup_of: str | None = None
    made: int | None = None
    starts: float | None = None
    elapsed: float | None = None
    progress: Progress | None = None
    left: float | None = None
    stage: str | None = None     # what a running job is doing now (Sampling, VAE decode...)
    stopping: bool = False       # a running job that was cancelled: its engine has been told, and has not let go yet
    overdue: bool = False        # a running job far past its estimate: the engine or the card may be stuck
    status: str | None = None
    error: str | None = None
    seconds: float | None = None
    finished: float | None = None
    card: str | None = None      # the card that runs it, or that root said will (root, on a machine with several)
    side: str | None = None      # a running job on one of its card's side engines: which (Side 3)
    card_id: str | None = None   # the card that runs it, by its engine's id: the same whatever its name (root)
    pin: str | None = None       # a waiting job: the engine root said runs it (Run on)
    why: str | None = None       # a running job taken ahead of others: why, as a label (dispatch.py)
    waits: str | None = None     # a waiting job whose turn it is: what it waits for, as a sentence
    anyway: bool | None = None   # it waits for a card free of other programs, and can be sent without waiting (care.py)
    tries: int | None = None     # a running job on its second or third try (its engine stopped under it, or it ran out of memory)
    remake: bool | None = None   # a failed job: New task can open it (it makes an image or a video; an Inspect job does not)


class QueueGroup(Out):
    key: str
    count: int
    seconds: float | None


class QueueData(Out):
    running: list[QueueJob]  # one for each engine at work, the one started first first
    pending: list[QueueJob]
    total: int
    shown: int
    short: list[str] = []  # the words of the search not looked for in the prompts' text: under three letters (queue.short_words)
    offset: int
    limit: int
    groups: list[QueueGroup]
    dups: int  # the waiting jobs that make an image again: the same as one ahead (repeats), or one already in the gallery
    repeats: int
    finished: list[QueueJob]
    done_at: float | None
    unknown: int
    now: float
    paused: bool
    held: str | None = None  # why no job starts, in a sentence, when nobody paused it (no room on a disk)


class QueueTotals(Out):
    total: int
    dups: int
    repeats: int
    done_at: float | None
    unknown: int
    now: float


class QueueFinished(Out):
    finished: list[QueueJob]


class QueueIds(Out):
    ids: list[str]  # in the order listed


class Moved(Out):
    moved: int
    skipped: int


class Cancelled(Out):
    cancelled: int


class Pinned(Out):
    pinned: int
