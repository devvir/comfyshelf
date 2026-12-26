"""What several edits share: making a clip from a source, and the ripple that keeps the rest of a track in step."""
from dataclasses import replace
from fractions import Fraction
from math import floor

from ..errors import EditError
from ..media import SourceFacts
from ..model import Clip, Project, Track
from ..time import Frames, Seconds

STILL_SECONDS = 5  # how long a still image lasts when placed without a length


def fitting(facts: SourceFacts, source_in: Seconds, rate: Fraction, speed: Fraction = Fraction(1)) -> Frames:
    """The most frames a clip can last reading its source from a moment, at a speed (a still image: a few seconds)."""
    if source_in < 0:
        raise EditError("A clip cannot start before the beginning of its source.")
    if facts.duration is None:
        return STILL_SECONDS * rate.numerator // rate.denominator or 1
    n = floor((facts.duration - source_in) * rate / speed)
    if n < 1:
        raise EditError("There is nothing left of the source after that point.")
    return n


def new_clip(project: Project, ids, clip_id: str | None, media: str, facts: SourceFacts, source_in: Seconds,
             length: Frames | None, at: Frames, speed: Fraction = Fraction(1)) -> Clip:
    n = fitting(facts, source_in, project.rate, speed) if length is None else length
    return Clip(id=clip_id or ids.new("clip"), media=media, facts=facts, start=at, length=n, source_in=source_in, speed=speed)


def split_at(track: Track, at: Frames, rate: Fraction, ids) -> Track:
    """The track with the clip under a frame split there, so an edit can start at that frame. Nothing happens at a cut."""
    under = [c for c in track.clips if c.start < at < c.end]
    if not under:
        return track
    if len(under) > 1:
        raise EditError("That point is inside a transition. Choose a point outside it.")
    c = under[0]
    left, right = c.cut(at, rate, c.id, ids.new("clip"))
    return with_parts(track, c, left, right)


def with_parts(track: Track, original: Clip, left: Clip, right: Clip) -> Track:
    """The track with a clip replaced by two parts: the left keeps what came into it, the right what went out."""
    transitions = tuple(replace(t, left=right.id) if t.left == original.id else t for t in track.transitions)
    return replace(track, transitions=transitions).with_clips([x for x in track.clips if x.id != original.id] + [left, right])


def ripple_from(track: Track, clip: Clip) -> Frames:
    """The first frame that moves when a clip's end moves: where the next clip starts (a transition makes it earlier)."""
    out = [t for t in track.transitions if t.left == clip.id]
    return clip.end - out[0].length if out else clip.end


def shift_after(track: Track, clip: Clip, by: Frames) -> Track:
    """The track with everything after a clip moved by a number of frames (the clip itself stays)."""
    return track.shifted(ripple_from(track, clip), by, keep={clip.id})


def without_transitions(track: Track, clip_id: str) -> Track:
    return replace(track, transitions=tuple(t for t in track.transitions if clip_id not in (t.left, t.right)))
