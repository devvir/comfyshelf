"""Whether adult content is allowed for whoever asks: root's setting for the machine, off unless it is turned on, and
root's word for the user (limits.py: never for the guest). What shows or writes something of ComfyShelf's own asks this
(the Explorer, the prompt helper)."""
from __future__ import annotations

from . import limits, prefs


def allowed() -> bool:
    return bool(prefs.now().comfy.explore.adult) and limits.allows("adult")
