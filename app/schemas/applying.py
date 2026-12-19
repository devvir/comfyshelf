"""A template applied to pictures or videos of the library (routes/applying.py)."""
from __future__ import annotations

from ._base import Out


class Applicable(Out):
    path: str
    menu: str        # its name in the Enhance menu
    applies_to: str  # images or videos


class Applied(Out):
    sent: int      # jobs queued
    skipped: int   # files of another kind, or gone
