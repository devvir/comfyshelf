"""The API's answers: the Explorer (app/explore)."""
from __future__ import annotations

from typing import Any

from ._base import Out


class ExploreChoice(Out):
    value: str
    label: str


class ExploreSite(Out):
    id: str
    label: str
    types: list[ExploreChoice]
    sorts: list[ExploreChoice]
    periods: list[ExploreChoice]
    bases: list[str]
    examples: bool           # it has pictures people made with a version
    identify: bool = False   # it knows the models here by asking a site (root starts that)


class ExploreOptions(Out):
    sites: list[ExploreSite]
    adult: bool              # adult content is shown (a setting, root's)
    can_download: bool       # this user may download models
    can_identify: bool = False  # this user may have the models here identified (root)


class ExploreCard(Out):
    source: str
    id: str
    name: str
    type: str
    base: str
    creator: str
    downloads: int
    likes: int
    preview: str | None      # a picture's address at the site, or none (the card shows the name)
    adult: bool
    page: str                # the model's page at the site
    version: str | None = None  # a model that is here: the version it is
    note: str | None = None     # and what to know about it: "Update", "Not at Civitai"
    file: str | None = None     # and its file in the models folder


class ExploreProgress(Out):
    """Identifying the models here: reading each file, asking the site."""
    running: bool
    done: int
    total: int
    current: str
    error: str | None
    found: int


class ExplorePage(Out):
    items: list[ExploreCard]
    next: str | None         # where to go on (given back as `after`), or the end


class ExploreMeta(Out):
    prompt: str | None = None
    negative: str | None = None
    sampler: str | None = None
    steps: int | str | None = None
    cfg: float | str | None = None
    seed: int | str | None = None
    size: str | None = None
    model: str | None = None
    scheduler: str | None = None
    clip_skip: float | None = None
    hires: str | None = None      # a second pass at a larger size, in a few words (shown, not applied)
    workflow: dict[str, Any] | None = None  # the ComfyUI workflow, where the site kept it


class ExplorePicture(Out):
    url: str
    thumb: str | None
    width: int | None
    height: int | None
    adult: bool
    meta: ExploreMeta | None  # how it was generated, when its maker shared it
    id: str | None = None     # its number at the site
    more: bool = False        # the site may say how it was generated when asked for this picture alone


class PictureCanvas(Out):
    workflow: dict[str, Any]
    full: bool  # false: made from the prompt and settings only


class ExploreFile(Out):
    name: str
    size: int
    url: str
    kind: str
    primary: bool
    format: str
    sha256: str
    folder: str               # where it would go in the models folder
    installed: str | None     # the folder it is in already, by name
    path: str | None = None
    cost: str | None = None   # what it takes of a card's memory and of the machine's, in words (costs.py)
    heavy: bool = False       # more than this machine has


class ExploreVersion(Out):
    id: str
    name: str
    base: str
    words: list[str]          # its trigger words
    published: str | None
    files: list[ExploreFile]
    pictures: list[ExplorePicture]


class ExploreModel(ExploreCard):
    description: str
    tags: list[str]
    gated: bool               # the site asks for an account that accepted its terms (a token in the settings)
    versions: list[ExploreVersion]
