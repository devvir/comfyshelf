from dataclasses import dataclass, replace

from ..model import Project
from . import Edit


@dataclass(frozen=True)
class Reverse(Edit):
    """Plays a clip backwards, or forwards again. It shows the same part of its source for as long."""
    name = "reverse"
    label = "Reverse"
    clip: str

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        return project.with_track(track.with_clips([replace(c, reversed=not c.reversed) if x.id == c.id else x for x in track.clips]))
