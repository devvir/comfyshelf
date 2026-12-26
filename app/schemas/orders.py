"""What the API answers to a request for jobs of the library's files (app/orders): one answer, whatever makes them."""
from __future__ import annotations

from ._base import Out


class Queued(Out):
    sent: int              # jobs in the queue now (Inspect: files)
    adding: int            # files stored, whose jobs are added from now on: several were asked for (order.done says how it ended)
    skipped: int           # made or queued already, or not files the work is for
    failed: int
    reasons: list[str]     # why files failed, the most common first
    prompt_ids: list[str]  # the jobs queued now


class AddingStopped(Out):
    stopped: int           # files whose jobs were still to be added
