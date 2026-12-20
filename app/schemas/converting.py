"""Convert to video (app/converting.py)."""
from __future__ import annotations

from ._base import Out


class VideoCandidate(Out):
    path: str          # the template (New task's workflow: "template:" + path)
    title: str
    description: str   # its purpose and description, a menu entry's starting description
    group: str         # where it is listed (Templates: Video, Yours...)
