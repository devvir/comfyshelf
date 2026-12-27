"""The states an image and a job are in, by name: the database keeps them as numbers (images.missing) and words
(queue.state), and every query names them from here.

In SQL, an f-string gives the stored value: f"missing = {IMG.PRESENT}" reads "missing = 0"."""
from __future__ import annotations

from enum import IntEnum, StrEnum


class IMG(IntEnum):
    """An image row's state (images.missing)."""
    PRESENT = 0   # its file is here
    MISSING = 1   # its file is gone (moved or deleted outside ComfyShelf)
    TRASHED = 2   # in the trash (its file in .trash, where it can be restored from)
    QUEUED = 3    # a job's image, not generated yet (placeholders.py)
    OWNED = 4     # an extension's own (owned.py): kept and read like any picture, and not in the gallery, its counts or its search


class JOB(StrEnum):
    """A queued job's state (queue.state)."""
    WAITING = "waiting"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


ACTIVE = (JOB.WAITING, JOB.RUNNING)  # in line or running: still to make its images
ENDED = (JOB.DONE, JOB.FAILED, JOB.CANCELLED)


def sql_in(states) -> str:
    """A list of states for SQL's IN: (0, 3), ('waiting', 'running')."""
    return "(" + ", ".join(str(int(s)) if isinstance(s, IntEnum) else f"'{s}'" for s in states) + ")"
