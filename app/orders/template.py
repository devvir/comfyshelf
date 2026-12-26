"""A template applied to pictures or videos: the Enhance menu's, one video from several pictures, and every way to extend.
A source is a file, or the several files one result is made from."""
from __future__ import annotations

from fastapi import HTTPException

from .. import comfy, sending
from ..choosing import GenError
from . import Outcome


def _form(request: dict, files: list[int]):
    from ..routes import applying  # (the routes use the orders)
    return applying, applying.ApplyIn(**{k: v for k, v in request.items() if k != "batch"}, image_ids=files)


def each(request: dict) -> int:
    applying, body = _form(request, [])
    return applying.seeds_each(body)


def work(c, sources: list, request: dict) -> Outcome:
    applying, body = _form(request, sources[0] if isinstance(sources[0], list) else sources)
    try:
        jobs, skipped, wrong = applying.jobs_of(c, body)
    except HTTPException as e:
        raise (comfy.ComfyError if e.status_code == 503 else GenError)(str(e.detail)) from None
    ids, _ = sending.queue(c, jobs)
    return Outcome(len(ids), skipped, sum(wrong.values()), wrong)
