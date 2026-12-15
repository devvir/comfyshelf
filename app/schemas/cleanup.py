"""Clean up (routes/cleanup.py)."""
from __future__ import annotations

from pydantic import BaseModel

from ._base import Out


class Unused(Out):
    n: int
    names: list[str]  # the first ones, to recognise


class CleanupFound(Out):
    prompts: Unused
    collections: Unused
    tags: Unused
    leftovers: Unused


class CleanupBody(BaseModel):
    kinds: list[str]


class CleanupGone(Out):
    prompts: int = 0
    collections: int = 0
    tags: int = 0
    leftovers: int = 0
