"""Sound files given to a task (app/sounds.py)."""
from __future__ import annotations

from ._base import Out


class SoundKept(Out):
    id: str      # what New task asks for it by
    label: str   # the file's name, as it was given
