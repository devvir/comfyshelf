"""Previews in sections: the timeline is cut into short sections, each rendered on its own and kept under a key.

A section's key is built from everything that can change what it shows (the format, and the clips, transitions and
track settings reaching into it, placed relative to the section), so an edit elsewhere on the timeline leaves it
alone and only the sections an edit touches are rendered again.
"""
import hashlib
import json
from fractions import Fraction
from math import ceil

from .codec import encode
from .model import Project

SECTION_SECONDS = 2


def section_length(rate: Fraction) -> int:
    """Frames in a section: about two seconds, whole frames."""
    return ceil(SECTION_SECONDS * rate)


def sections(project: Project) -> list[tuple[int, int]]:
    """The (start, end) frames of each section, covering the whole timeline."""
    n, total = section_length(project.rate), project.duration
    return [(s, min(s + n, total)) for s in range(0, total, n)]


def key(project: Project, start: int, end: int, salt: str = "") -> str:
    """A key that changes exactly when what the frames start..end show changes. `salt` adds what the caller renders
    them with (a size, a quality)."""
    tracks = []
    for t in project.tracks:
        clips = [c for c in t.clips if c.start < end and c.end > start]
        ids = {c.id for c in clips}
        tracks.append({
            "kind": t.kind, "muted": t.muted, "hidden": t.hidden,
            "clips": [{**encode(c), "start": c.start - start, "id": None} for c in clips],
            "transitions": [{"left": [c.id for c in clips].index(x.left), "right": [c.id for c in clips].index(x.right),
                             "length": x.length, "kind": x.kind} for x in t.transitions if x.left in ids and x.right in ids],
        })
    data = {"w": project.width, "h": project.height, "rate": encode(project.rate), "sr": project.sample_rate,
            "length": end - start, "tracks": tracks, "salt": salt}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:32]
