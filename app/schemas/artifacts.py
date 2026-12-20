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


class BackInGallery(Out):
    id: int  # the image back in the gallery
