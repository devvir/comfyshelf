from dataclasses import dataclass
from fractions import Fraction

from ..media import SourceFacts
from ..model import Project
from . import Edit
from ._common import new_clip, split_at


@dataclass(frozen=True)
class Insert(Edit):
    """Puts a source on a track at a frame, pushing everything from there later (a clip under the frame is split)."""
    name = "insert"
    label = "Insert"
    track: str
    media: str
    facts: SourceFacts
    source_in: Fraction = Fraction(0)
    length: int | None = None   # frames; the rest of the source by default
    at: int | None = None       # the frame; the end of the track by default
    id: str | None = None

    def change(self, project: Project, ids) -> Project:
        track = project.track(self.track)
        at = track.end if self.at is None else self.at
        clip = new_clip(project, ids, self.id, self.media, self.facts, self.source_in, self.length, at)
        track = split_at(track, at, project.rate, ids).shifted(at, clip.length)
        return project.with_track(track.with_clips(list(track.clips) + [clip]))
