from dataclasses import dataclass, replace
from fractions import Fraction

from .. import effects
from ..errors import EditError
from ..model import Clip, Effect, Project
from . import Edit
from ._common import with_parts

HOLD_SECONDS = 2  # how long a frame is held when no length is given


def still(e: Effect) -> Effect:
    """An effect as it is at one moment: split where it begins, then where it ends, the part in between. A fade or a
    movement has none of itself left there; a colour is unchanged."""
    kind = effects.kind(e.kind)
    return replace(e, params=kind.halves(kind.halves(dict(e.params), 0.0)[0], 1.0)[1])


@dataclass(frozen=True)
class Freeze(Edit):
    """Holds the frame a video clip shows at a point of the timeline, then plays on from it.

    The held frame is a clip of its own, put in before that frame. What follows on the same track moves later by its
    length. It keeps the clip's look (colour, transform, text) as it is at that moment, and is silent.
    """
    name = "freeze"
    label = "Freeze frame"
    clip: str
    at: int                   # a frame of the timeline inside the clip
    length: int | None = None  # in frames; two seconds when not given
    id: str | None = None      # for the held frame; the part after it gets a new id too

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        rate = project.rate
        if c.held:
            raise EditError("This frame is already held. Drag its end to hold it for longer.")
        if not c.facts.duration or not c.facts.has_video:
            raise EditError("Only a video's frame can be held. A picture is already still: drag its end to show it for longer.")
        if not c.start <= self.at < c.end:
            raise EditError("The frame to hold must be inside the clip.")
        lead = sum(t.length for t in track.transitions if t.right == c.id)
        tail = sum(t.length for t in track.transitions if t.left == c.id)
        if self.at < c.start + lead or self.at >= c.end - tail:
            raise EditError("A frame inside a transition cannot be held. Choose a frame outside it.")
        n = round(HOLD_SECONDS * rate) if self.length is None else self.length
        if n < 1:
            raise EditError("A held frame must last at least one frame.")
        k = self.at - c.start
        step = c.speed / rate
        # the moment the frame at `at` shows: forwards, k frames on; backwards, the last frame before what is left
        moment = c.source_in + (c.length - k - 1) * step if c.reversed else c.source_in + k * step
        moment = max(Fraction(0), min(moment, c.facts.duration - 1 / rate))
        held_id = self.id or ids.new("clip")
        if k:
            left, rest = c.cut(self.at, rate, c.id, ids.new("clip"))
            track = with_parts(track, c, left, rest)
        else:
            rest = c
        hold = Clip(id=held_id, media=c.media, facts=c.facts, start=self.at, length=n, source_in=moment, speed=Fraction(0),
                    effects=tuple(still(e) for e in rest.effects))
        track = track.shifted(self.at, n)
        return project.with_track(track.with_clips([*track.clips, hold]))
