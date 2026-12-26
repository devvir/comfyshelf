from dataclasses import dataclass, replace
from typing import Literal

from ..errors import EditError
from ..model import Project
from . import Edit
from ._common import shift_after


@dataclass(frozen=True)
class Trim(Edit):
    """Moves one edge of a clip to a frame, showing more or less of its source.

    With ripple the clip keeps its place and everything after it on the track moves to stay right behind it; without,
    nothing else moves and the edge can only go as far as the neighbouring clip.
    """
    name = "trim"
    label = "Trim"
    clip: str
    edge: Literal["start", "end"]
    to: int
    ripple: bool = False

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        joined = [t for t in track.transitions if (t.right if self.edge == "start" else t.left) == c.id]
        if joined and not self.ripple:
            raise EditError("That edge has a transition. Trim with ripple, or remove the transition first.")
        if self.edge == "end":
            trimmed = c.with_end_edge(self.to, project.rate)
        else:
            trimmed = c.with_start_edge(self.to, project.rate)
            if self.ripple:  # the clip stays where it starts; what follows takes up the difference
                trimmed = replace(trimmed, start=c.start)
        if trimmed.length < 1:
            raise EditError("A clip must last at least one frame.")
        if self.ripple:
            track = shift_after(track, c, trimmed.end - c.end)
        return project.with_track(track.with_clips([trimmed if x.id == c.id else x for x in track.clips]))
