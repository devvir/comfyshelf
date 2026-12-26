"""The edit: a project of tracks, each a row of clips, with transitions between neighbours and effects on clips.

Everything here is immutable. An edit (`edits/`) takes a project and returns a new one, checked whole
(`Project.checked`), so a project is never in a state its rules do not allow; undo is keeping the old one.

Rules a project always keeps:
- Positions and lengths are whole frames at the project's rate; a clip is at least one frame long.
- A clip never reads outside its source.
- Clips on a track do not overlap, except two neighbours joined by a transition, which overlap by exactly its length.
- A clip carries picture only on a video track and sound only if its source has it.

Tracks are listed bottom first: a later video track is drawn over the earlier ones. A clip on a video track plays its
source's sound too; audio tracks hold sound alone.
"""
from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import Literal, Mapping

from . import effects as effect_kinds
from . import transitions as transition_kinds
from .errors import EditError
from .media import SourceFacts
from .time import Frames, Seconds

TrackKind = Literal["video", "audio"]


@dataclass(frozen=True)
class Effect:
    id: str
    kind: str
    params: Mapping[str, effect_kinds.Value] = field(default_factory=dict)


@dataclass(frozen=True)
class Clip:
    id: str
    media: str                  # opaque: the host knows what it is (ports.MediaStore)
    facts: SourceFacts
    start: Frames               # where the clip begins on its track
    length: Frames              # how long it lasts on the track
    source_in: Seconds          # the earliest moment of the source it shows
    speed: Fraction = Fraction(1)  # 2 plays twice as fast, 1/2 at half speed, 0 holds the frame at source_in
    reversed: bool = False      # plays its part of the source backwards
    effects: tuple[Effect, ...] = ()
    silent: bool = False        # its own sound is off

    @property
    def end(self) -> Frames:
        return self.start + self.length

    @property
    def held(self) -> bool:
        """A held frame: one moment of a video, shown for the clip's whole length."""
        return self.speed == 0

    def span(self, rate: Fraction) -> Seconds:
        """How much of the source the clip shows."""
        return self.length * self.speed / rate

    def source_out(self, rate: Fraction) -> Seconds:
        """The end of the part of the source the clip shows."""
        return self.source_in + self.span(rate)

    def cut(self, at: Frames, rate: Fraction, left_id: str, right_id: str) -> "tuple[Clip, Clip]":
        """The clip split at a frame on the track, into the part before and the part after; effects go with both."""
        k = at - self.start
        if not 0 < k < self.length:
            raise EditError("A clip can only be split inside it, not at its edges.")
        step = self.speed / rate
        if self.reversed:  # the part shown first is the end of its piece of the source
            left_in, right_in = self.source_in + (self.length - k) * step, self.source_in
        else:
            left_in, right_in = self.source_in, self.source_in + k * step
        halves = [effect_kinds.kind(e.kind).halves(dict(e.params), k / self.length) for e in self.effects]
        left = replace(self, id=left_id, length=k, source_in=left_in,
                       effects=tuple(replace(e, params=h[0]) for e, h in zip(self.effects, halves)))
        right = replace(self, id=right_id, start=at, length=self.length - k, source_in=right_in,
                        effects=tuple(replace(e, params=h[1]) for e, h in zip(self.effects, halves)))
        return left, right

    def with_start_edge(self, at: Frames, rate: Fraction) -> "Clip":
        """The clip with its start edge moved to a frame (later shortens it, earlier shows more of the source)."""
        d = at - self.start
        source_in = self.source_in if self.reversed else self.source_in + d * self.speed / rate
        return replace(self, start=at, length=self.length - d, source_in=source_in)

    def with_end_edge(self, at: Frames, rate: Fraction) -> "Clip":
        """The clip with its end edge moved to a frame."""
        d = at - self.end
        source_in = self.source_in - d * self.speed / rate if self.reversed else self.source_in
        return replace(self, length=self.length + d, source_in=source_in)


@dataclass(frozen=True)
class Transition:
    id: str
    left: str     # the clip it leaves
    right: str    # the clip it enters: it starts `length` frames before the left one ends
    length: Frames
    kind: str = "dissolve"


@dataclass(frozen=True)
class Track:
    id: str
    kind: TrackKind
    clips: tuple[Clip, ...] = ()
    transitions: tuple[Transition, ...] = ()
    muted: bool = False
    hidden: bool = False

    @property
    def end(self) -> Frames:
        return max((c.end for c in self.clips), default=0)

    def clip(self, clip_id: str) -> Clip | None:
        return next((c for c in self.clips if c.id == clip_id), None)

    def transition(self, transition_id: str) -> Transition | None:
        return next((t for t in self.transitions if t.id == transition_id), None)

    def transition_between(self, left: str, right: str) -> Transition | None:
        return next((t for t in self.transitions if t.left == left and t.right == right), None)

    def touching(self, clip_id: str) -> tuple[Transition, ...]:
        return tuple(t for t in self.transitions if clip_id in (t.left, t.right))

    def with_clips(self, clips: "tuple[Clip, ...] | list[Clip]") -> "Track":
        """The track holding these clips, in order. Transitions whose clips are gone go too."""
        kept = sorted(clips, key=lambda c: (c.start, c.id))
        ids = {c.id for c in kept}
        return replace(self, clips=tuple(kept), transitions=tuple(t for t in self.transitions if t.left in ids and t.right in ids))

    def shifted(self, from_frame: Frames, by: Frames, keep: "set[str] | None" = None) -> "Track":
        """The track with every clip starting at or after a frame moved by a number of frames (a ripple)."""
        keep = keep or set()
        return self.with_clips([replace(c, start=c.start + by) if c.start >= from_frame and c.id not in keep else c for c in self.clips])

    def clip_at(self, frame: Frames) -> Clip | None:
        """The clip covering a frame (the later one where two overlap in a transition)."""
        hits = [c for c in self.clips if c.start <= frame < c.end]
        return hits[-1] if hits else None


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    width: int
    height: int
    rate: Fraction
    tracks: tuple[Track, ...] = ()
    sample_rate: int = 48000

    @property
    def duration(self) -> Frames:
        return max((t.end for t in self.tracks), default=0)

    def track(self, track_id: str) -> Track:
        t = next((t for t in self.tracks if t.id == track_id), None)
        if t is None:
            raise EditError("That track is not in the project.")
        return t

    def find(self, clip_id: str) -> tuple[Track, Clip]:
        for t in self.tracks:
            c = t.clip(clip_id)
            if c:
                return t, c
        raise EditError("That clip is not in the project.")

    def find_transition(self, transition_id: str) -> tuple[Track, Transition]:
        for t in self.tracks:
            tr = t.transition(transition_id)
            if tr:
                return t, tr
        raise EditError("That transition is not in the project.")

    def with_track(self, track: Track) -> "Project":
        return replace(self, tracks=tuple(track if t.id == track.id else t for t in self.tracks))

    def checked(self) -> "Project":
        """This project, if it keeps every rule; otherwise an EditError naming the first one broken."""
        if self.width < 16 or self.height < 16 or self.width % 2 or self.height % 2:
            raise EditError("The picture size must be even and at least 16 by 16 pixels.")
        if self.rate <= 0:
            raise EditError("The frame rate must be above zero.")
        if len({t.id for t in self.tracks}) != len(self.tracks):
            raise EditError("Two tracks have the same id.")
        seen: set[str] = set()
        for t in self.tracks:
            _check_track(t, self.rate, seen)
        return self


def _check_track(track: Track, rate: Fraction, seen: set[str]) -> None:
    for c in track.clips:
        if c.id in seen:
            raise EditError("Two clips have the same id.")
        seen.add(c.id)
        _check_clip(c, track, rate)
    pairs = {(t.left, t.right): t for t in track.transitions}
    if len(pairs) != len(track.transitions):
        raise EditError("Two clips can be joined by one transition only.")
    for a, b in zip(track.clips, track.clips[1:]):
        t = pairs.pop((a.id, b.id), None)
        if t is None:
            if b.start < a.end:
                raise EditError("Clips on a track cannot overlap. Add a transition to blend one into the next.")
            continue
        transition_kinds.kind(t.kind)
        if t.length < 1:
            raise EditError("A transition must last at least one frame.")
        if b.start != a.end - t.length:
            raise EditError("A transition's clips must overlap by exactly its length.")
    if pairs:
        raise EditError("A transition can only join two clips that follow each other on a track.")
    for c in track.clips:  # a clip's transitions at both ends must leave it showing on its own in between
        if sum(t.length for t in track.touching(c.id)) > c.length:
            raise EditError("A clip is too short for the transitions at its ends.")


def _check_clip(c: Clip, track: Track, rate: Fraction) -> None:
    if c.length < 1:
        raise EditError("A clip must last at least one frame.")
    if c.start < 0:
        raise EditError("A clip cannot start before the beginning of the timeline.")
    if c.speed < 0:
        raise EditError("The speed must be above zero. Reverse the clip to play it backwards.")
    if c.held:
        if not c.facts.duration or not c.facts.has_video:
            raise EditError("Only a frame of a video can be held.")
        if c.reversed:
            raise EditError("A held frame cannot be played backwards.")
        if c.source_in >= c.facts.duration:
            raise EditError("A held frame must be a moment inside its video.")
    if c.source_in < 0:
        raise EditError("A clip cannot start before the beginning of its source.")
    if c.facts.duration is not None and c.source_out(rate) > c.facts.duration:
        raise EditError("A clip cannot run past the end of its source.")
    if track.kind == "video" and not c.facts.has_video:
        raise EditError("Sound alone goes on an audio track.")
    if track.kind == "audio" and not c.facts.has_audio:
        raise EditError("This source has no sound to put on an audio track.")
    if len({e.id for e in c.effects}) != len(c.effects):
        raise EditError("Two effects on a clip have the same id.")
    for e in c.effects:
        kind = effect_kinds.kind(e.kind)
        if kind.applies_to == "video" and (track.kind != "video" or not c.facts.has_video):
            raise EditError(f"{kind.label} changes the picture, and this clip has none.")
        if kind.applies_to == "audio" and not c.facts.has_audio:
            raise EditError(f"{kind.label} changes the sound, and this clip has none.")
        if dict(e.params) != kind.settle(dict(e.params)):
            raise EditError(f"{kind.label} is missing some of its settings.")
