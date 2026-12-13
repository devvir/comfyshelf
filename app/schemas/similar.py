"""Similar images (routes/similar.py)."""
from __future__ import annotations

from ._base import Out


class Measure(Out):
    id: str
    label: str
    about: str
    cut: int      # how close counts for this user, unless the page says otherwise (0-100)
    ready: int    # images of the space the measure can compare
    of: int       # images of the space


class Near(Out):
    id: str
    label: str
    cut: int
    count: int | None  # other images at least that close; None: nothing to compare yet
