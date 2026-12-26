from dataclasses import dataclass
from fractions import Fraction

from ..media import SourceFacts
from ..model import Project
from . import Edit
from ._common import new_clip, split_at, without_transitions


@dataclass(frozen=True)
class Overwrite(Edit):
    """Puts a source on a track at a frame, over whatever is there; nothing else moves."""
    name = "overwrite"
    label = "Overwrite"
    track: str
    media: str
    facts: SourceFacts
    source_in: Fraction = Fraction(0)
    length: int | None = None
    at: int = 0
    id: str | None = None

    def change(self, project: Project, ids) -> Project:
        clip = new_clip(project, ids, self.id, self.media, self.facts, self.source_in, self.length, self.at)
        track = split_at(split_at(project.track(self.track), clip.start, project.rate, ids), clip.end, project.rate, ids)
        covered = [c for c in track.clips if c.start >= clip.start and c.end <= clip.end]
        for c in covered:  # a split inside a transition has already failed, so only covered clips' transitions go
            track = without_transitions(track, c.id)
        return project.with_track(track.with_clips([c for c in track.clips if c not in covered] + [clip]))
