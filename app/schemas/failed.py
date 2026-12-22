"""Failed jobs (routes/failed.py)."""
from __future__ import annotations

from ._base import Out
from .queue import QueueJob


class FailedGroup(Out):
    error: str          # how these jobs failed: the first line of their error
    key: str            # what names the group to the server
    n: int
    last: float | None  # when the last of them failed


class FailedJobs(Out):
    total: int
    groups: list[FailedGroup]
    jobs: list[QueueJob]


class FailedDone(Out):
    n: int
