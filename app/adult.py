"""Whether adult content is allowed here: root's setting, off unless it is turned on, and never for the guest. What shows
or writes something of ComfyShelf's own asks this (the Explorer, the prompt helper)."""
from __future__ import annotations

from . import prefs, users


def allowed() -> bool:
    w = users.current()
    return bool(prefs.now().comfy.explore.adult) and not (w and w.guest)
