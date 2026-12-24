from dataclasses import dataclass, replace
from fractions import Fraction

from .. import effects
from ..media import SourceFacts
from ..model import Project
from . import Edit


@dataclass(frozen=True)
class ReplaceSource(Edit):
    """Shows another source in a clip's place, for exactly as long, at the same speed. Its effects stay where they
    still apply (an effect on the sound goes if the new source has none)."""
    name = "replace"
    label = "Replace"
    clip: str
    media: str
    facts: SourceFacts
    source_in: Fraction = Fraction(0)

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        kept = tuple(e for e in c.effects if effects.kind(e.kind).applies_to != "audio" or self.facts.has_audio)
        kept = tuple(e for e in kept if effects.kind(e.kind).applies_to != "video" or self.facts.has_video)
        changed = replace(c, media=self.media, facts=self.facts, source_in=self.source_in, effects=kept)
        return project.with_track(track.with_clips([changed if x.id == c.id else x for x in track.clips]))
