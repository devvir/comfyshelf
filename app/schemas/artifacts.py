"""Artifacts (routes/artifacts.py): the pictures an image keeps of how it was made."""
from __future__ import annotations

from ._base import Out
from .tasks import TaskDetail


class Artifact(Out):
    id: int
    kind: str          # step | input | original | extended | part
    label: str
    ord: int
    file: str          # its picture's URL
    thumb: str         # a small one
    width: int | None = None
    height: int | None = None
    video: bool = False  # a video, else a picture
    sound: bool = False  # a sound the task was given: heard, with no picture (thumb is empty)
    given: bool = False  # what a job not done yet is made from: its result will keep it. Nothing to undo or delete yet
    image: int | None = None  # the image of the gallery with the same content (given: id is then its own, below zero)
    sha256: str | None = None


class ArtifactDetail(Out):
    """One artifact with what is known of it: its file, and how it was made."""
    file: str
    thumb: str
    label: str
    sha256: str
    size: int
    width: int | None = None
    height: int | None = None
    video: bool = False
    image: int | None = None          # the image of the gallery with the same content
    made: TaskDetail | None = None    # its model, sampling and prompt (none: the file does not say)


class BackInGallery(Out):
    id: int  # the image back in the gallery


class ArtifactsDeleted(Out):
    jobs: list[str]  # the jobs whose artifacts were deleted (their images' lists change)
