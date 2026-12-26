"""Films: scripts of several scenes (app/films.py)."""
from __future__ import annotations

from typing import Any

from ._base import Out
from .orders import Queued


class FilmVideo(Out):
    id: int
    thumb: str
    file: str


class FilmScene(Out):
    id: int
    prompt: str
    seconds: float
    seed: int
    state: str                      # adding | waiting | running | done | failed | none (no job and no video)
    error: str | None = None
    job: str | None = None
    video: FilmVideo | None = None


class FilmPicture(Out):
    id: int
    thumb: str | None               # none: the picture is no longer in the gallery


class Film(Out):
    id: int
    title: str
    path: str                       # the template its scenes are made with
    pictures: list[FilmPicture]
    common: str                     # said of every scene
    music: bool                     # its scenes may have music of their own
    keep: bool                      # the film as it was stays in the gallery when it is joined again
    settings: dict[str, Any]        # the template's settings changed
    scenes: list[FilmScene]
    video: FilmVideo | None = None  # the film, once joined
    joining: bool = False           # every scene is there, and the film is being made from them
    error: str | None = None        # why it could not be joined


class FilmListed(Out):
    id: int
    title: str
    scenes: int
    done: int
    failed: int
    changed_at: float
    thumb: str | None
    video: int | None               # the film, once joined


class FilmSaved(Out):
    film: Film
    queued: Queued                  # the scenes whose video has to be made
