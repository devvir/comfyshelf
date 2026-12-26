"""What something needs to work, and what of it is missing (app/needs)."""
from __future__ import annotations

from ._base import Out
from .enhance import Missing


class Needs(Out):
    missing: list[Missing]
    unknown: str | None = None  # it cannot be told now, and why (the engine is not answering)
