"""Convert to video (app/routes/converting.py)."""
from __future__ import annotations

from ._base import Out


class VideoMenuEntry(Out):
    label: str
    workflow: str  # what New task opens with
    key: str       # what the setting convert.menu.families names it by
