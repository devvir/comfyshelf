"""Inspect: a source is an image. What checkers with other settings did was asked about before (jobs.asks)."""
from __future__ import annotations

from .. import context, side
from ..inspection import jobs
from . import Outcome


def each(request: dict) -> int:
    return 1


def multiple() -> int:
    return side.per_job()


def work(c, sources: list[int], request: dict) -> Outcome:
    r = jobs.submit(c, sources, request, context.comfy_client)
    return Outcome(r["sent"], r["queued"] + r["checked"], r["failed"], r["why"])
