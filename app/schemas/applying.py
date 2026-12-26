"""A template applied to pictures or videos of the library (routes/applying.py)."""
from __future__ import annotations

from typing import Any

from ._base import Out
from .enhance import Missing


class Together(Out):
    """A template that makes one result from several pictures picked together."""
    min: int
    max: int
    tag: str | None = None  # how its model is told of one ("<Picture {n}>"): the prompt says picture 1, and is given that
    names: list[str] = []  # what each is, in order (First frame, Last frame); none: Picture 1, Picture 2...


class Applicable(Out):
    path: str
    menu: str        # its name in the Enhance menu
    applies_to: str  # images or videos
    label: str | None = None  # its name under its family (a workflow that starts from a picture, extending: app/extending.py)
    family: str | None = None
    family_label: str | None = None
    together: Together | None = None
    scenes: bool = False  # it can make the scenes of a movie, from the pictures of who is in each (extensions/movies)
    keeps_source: bool = False  # its source becomes an artifact of the result (Extend): it can be undone and tried again


class ApplySetting(Out):
    name: str
    kind: str                        # INT, FLOAT, STRING, BOOLEAN or COMBO
    value: Any = None
    options: list[Any] | None = None  # a COMBO's choices
    multiline: bool = False
    placeholder: str | None = None   # an example, shown while the field is empty
    min: float | None = None
    max: float | None = None
    step: float | None = None
    random: bool = False             # a seed: chosen as New task's seeds (this same, random, a list), not as a field
    labels: dict[str, str] | None = None  # a COMBO's choices that have a name of the user's (an alias): shown in their place
    follows: dict[str, Any] | None = None  # a low-noise model's: {"setting": the high-noise one's, "pairs": {high file: its low file}}
    points: bool = False             # points on the file's first frame (where a person is): JSON [{"x", "y"}] in its pixels
    tip: str = ""                    # what it does, shown on its name (the template's spec: "tips")
    field: str = ""                  # what it sets (sampler, steps, encoders...): More settings holds the fields the user keeps there


class Stored(Out):
    name: str                  # a model file only the archive or backup has
    setting: str | None = None  # the setting that names it: loaded from there only while that setting still names it


class PickPreview(Out):
    prompt_id: str  # the job that shows who the points pick (/api/canvas/run/{prompt_id}: its picture)


class ApplySettings(Out):
    title: str
    menu: str
    settings: list[ApplySetting]
    missing: list[Missing]  # model files the engine lacks, with where to get them
    seed: int | None = None  # the seed of the try made again (Retry): "This same seed"
    archived: list[Stored] = []  # model files it would load from the archive or backup (slower this time, brought back after)
