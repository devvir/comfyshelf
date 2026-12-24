from dataclasses import dataclass, replace
from fractions import Fraction
from math import floor

from ..errors import EditError
from ..model import Project
from . import Edit
from ._common import shift_after


@dataclass(frozen=True)
class SetSpeed(Edit):
    """Plays a clip faster or slower over the same part of its source, so it gets shorter or longer.

    With ripple what follows on the track moves with its end; without, a clip that grows needs room after it.
    """
    name = "speed"
    label = "Speed"
    clip: str
    speed: Fraction
    ripple: bool = True

    def change(self, project: Project, ids) -> Project:
        if self.speed <= 0:
            raise EditError("The speed must be above zero. Reverse the clip to play it backwards.")
        track, c = project.find(self.clip)
        if c.held:
            raise EditError("A held frame has no speed. Make it longer or shorter by dragging its edges.")
        length = floor(c.span(project.rate) * project.rate / self.speed)
        if length < 1:
            raise EditError("At that speed the clip would last less than a frame.")
        changed = replace(c, speed=self.speed, length=length)
        if self.ripple:
            track = shift_after(track, c, changed.end - c.end)
        return project.with_track(track.with_clips([changed if x.id == c.id else x for x in track.clips]))
