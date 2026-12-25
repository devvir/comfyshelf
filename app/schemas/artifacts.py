"""Artifacts (routes/artifacts.py): the pictures an image keeps of how it was made."""
from __future__ import annotations

from ._base import Out


class Artifact(Out):
    id: int
    kind: str          # step | original
    label: str
    ord: int
    file: str          # its picture's URL
    thumb: str         # a small one
    width: int | None = None
    height: int | None = None
    video: bool = False  # a video, else a picture
    given: bool = False  # what a job not done yet is made from: its result will keep it. Nothing to undo or delete yet
    image: int | None = None  # given, and an image of the gallery: which (id is then its own, below zero)


class BackInGallery(Out):
    id: int  # the image back in the gallery


class ArtifactsDeleted(Out):
    jobs: list[str]  # the jobs whose artifacts were deleted (their images' lists change)
