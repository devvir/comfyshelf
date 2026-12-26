"""The API's answers: images."""
from __future__ import annotations

from typing import Any

from ._base import Out


class Lora(Out):
    name: str
    alias: str | None = None
    strength: float | None = None


class AttrValue(Out):
    value: Any
    own: bool = False             # its own, over its prompt's (an attribute set on the prompt)


class PromptGroup(Out):
    hash: str            # the group's prompt: its oldest
    alias: str | None
    prompts: int         # how many prompts the group holds


class Card(Out):
    """An image as the gallery lists it."""
    trashed: float | None = None  # when it was deleted (in the trash)
    row: int | None = None        # in rows: its row's place on the page, from 0
    row_id: str | None = None     # in rows: its row's short name (a custom order of rows is kept by it)
    attrs: dict[str, AttrValue] = {}  # the values of attributes people give (app/attributes), by attribute id
    extended_from: int | None = None  # a video made by extending another: the artifact that is the video before
    applied_from: int | None = None   # a file a template was applied to: the artifact that is the file it started from
    applied_with: str | None = None   # and that template's name in the Enhance menu
    film: int | None = None           # the film it is, or is a scene of (app/films.py)
    id: int
    v: str
    thumb: str
    file: str
    path: str
    width: int | None
    duration: float | None = None  # a video's length in seconds (None: a picture, or not known yet)
    made_size: list[int] | None = None  # the size it was generated at, where a later pass enlarged it (made.py); None: the file's
    height: int | None
    model: str | None
    model_alias: str | None
    loras: list[Lora]
    seed: int | None
    steps: int | None
    cfg: float | None
    sampler: str | None
    scheduler: str | None
    prompt_hash: str | None
    prompt_alias: str | None
    prompt_group: PromptGroup | None = None  # its prompt is shown with similar ones (Settings > Gallery > Prompts)
    has_meta: int
    parse_error: str | None
    stars: int
    auto: int | None
    auto_state: str | None
    family: str | None
    family_label: str | None
    collection: str = "default"  # where it lives (its own, else its prompt's)
    tags: list[str] = []         # its own, else its prompt's
    own_collection: bool = False
    own_tags: bool = False
    making: str | None = None    # not generated yet: its job's id (no file yet)


class LabelCount(Out):
    name: str
    n: int
    last: float | None = None


class Forgotten(Out):
    forgotten: list[str]  # the collections deleted


class Labels(Out):
    tags: list[LabelCount]         # newest use first
    collections: list[LabelCount]


class Inspection(Out):
    """What one checker found in the image (Inspect)."""
    checker: str
    label: str
    verdict: str          # clean | flagged | skipped | failed (it could not look: said says why)
    flaws: list[str]
    said: str
    model: str | None
    at: float | None


class NamedPrompt(Out):
    """One of a workflow's prompts: its name (its node's title, or its sampler's), and its words."""
    label: str
    positive: str | None = None
    negative: str | None = None


class Fact(Out):
    """Something chosen for a file or a job, as the side panel shows it (app/facts.py)."""
    group: str   # model | sampling | video | settings | applied
    label: str
    value: str


class SamplingPass(Out):
    """One pass of a split schedule: its model, the steps it runs, how it samples, and whether it adds noise."""
    model: str | None = None
    loras: list[Lora] = []
    start: int | None = None
    end: int | None = None
    sampler: str | None = None
    scheduler: str | None = None
    cfg: float | None = None
    shift: float | None = None
    noise: bool = True


class ImageDetail(Card):
    """One image with everything (the side panel)."""
    positive: str | None
    positive_g: str | None
    positive_l: str | None
    negative: str | None
    sha256: str
    size: int
    full_path: str
    denoise: float | None
    made_at: float | None
    aesthetic: float | None
    match: float | None
    auto_reason: str | None
    graph_nodes: int
    guidance: float | None = None
    shift: float | None = None
    facts: list[Fact] = []  # what else was chosen for it, in groups
    passes: list[SamplingPass] = []  # a schedule split in passes (Wan 2.2's high and low noise): each one
    frames: list[str] = []
    fps: float | None = None  # a video's frame rate
    frame_count: int | None = None  # a video's frames (Trim)  # a video: evenly spaced frames, to look through it without playing it
    prompts: list[NamedPrompt] = []  # more than one prompt (two passes, a video's parts, a face fix's own): each one, the main first
    target: str | None = None
    inspections: list[Inspection] = []
    artifacts: int = 0        # how many artifacts its job kept (artifacts.py): /api/images/{id}/artifacts lists them


class ImagesPage(Out):
    total: int                 # the images (waiting jobs shown are not counted)
    items: list[Card]
    pages: int | None = None   # how many pages, the waiting jobs shown counted in (in rows: pages of whole rows)
    offset: int = 0            # the cards before this page's first: its place in the whole list
    jobs: int = 0              # the waiting jobs listed among the images (the list is total + jobs long)
    starts: list[int] | None = None  # in rows: the cards before each page's first (without rows, every page but the last has as many)
    page: int | None = None    # in rows: the page given (the last one, when one past it was asked for)


class ImagesStill(Out):
    items: list[Card]        # the cards asked for, as they are now
    out: list[int]           # those no longer matching the filters


class JobImages(Out):
    items: list[Card]        # the jobs' images (a job that ended without one has none)


class ImageIds(Out):
    ids: list[int]
    usable: int


class Rated(Out):
    rated: int
    stars: int


class Deleted(Out):
    trashed: int
    already_gone: int
    changed: int
    read_only: int  # in a read-only folder (images made before): kept
    trash: str
    destroyed: int = 0  # deleted for good (asked with for_good): those sent to the trash here, and those there already
    unused_collections: list[str] = []  # as Destroyed


class Restored(Out):
    restored: int
    gone: int  # the file was no longer in the trash: forgotten


class Destroyed(Out):
    destroyed: int
    unused_collections: list[str] = []  # collections nothing uses any more: no image, in the trash or queued
