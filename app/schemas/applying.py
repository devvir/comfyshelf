"""A template applied to pictures or videos of the library (routes/applying.py)."""
from __future__ import annotations

from typing import Any

from ._base import Out
from .enhance import Missing


class Applicable(Out):
    path: str
    menu: str        # its name in the Enhance menu
    applies_to: str  # images or videos
    keeps_source: bool = False  # its source becomes an artifact of the result (Extend): it can be undone and tried again


class ApplySetting(Out):
    name: str
    kind: str                        # INT, FLOAT, STRING, BOOLEAN or COMBO
    value: Any = None
    options: list[Any] | None = None  # a COMBO's choices
    multiline: bool = False
    min: float | None = None
    max: float | None = None
    step: float | None = None
    random: bool = False             # a seed: chosen as New task's seeds (this same, random, a list), not as a field
    points: bool = False             # points on the file's first frame (where a person is): JSON [{"x", "y"}] in its pixels


class PickPreview(Out):
    prompt_id: str  # the job that shows who the points pick (/api/canvas/run/{prompt_id}: its picture)


class ApplySettings(Out):
    title: str
    menu: str
    settings: list[ApplySetting]
    missing: list[Missing]  # model files the engine lacks, with where to get them
    seed: int | None = None  # the seed of the try made again (Retry): "This same seed"
    archived: list[str] = []  # model files it would load from the model archive (slower this time, restored after)


class Applied(Out):
    sent: int      # jobs queued
    skipped: int   # files of another kind, or gone
