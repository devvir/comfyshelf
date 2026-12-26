"""Enhance: a source is an image."""
from __future__ import annotations

from .. import context, enhance
from . import Outcome


def each(request: dict) -> int:
    return 1


def work(c, sources: list[int], request: dict) -> Outcome:
    r = enhance.submit(c, sources, request["kind"], request, context.comfy_client)
    return Outcome(r["sent"], r["exists"] + r["queued"], r["failed"], r["why"])
