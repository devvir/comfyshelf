from dataclasses import dataclass, replace

from ..model import Project
from . import Edit


@dataclass(frozen=True)
class RemoveTrack(Edit):
    name = "remove_track"
    label = "Remove track"
    track: str

    def change(self, project: Project, ids) -> Project:
        project.track(self.track)
        return replace(project, tracks=tuple(t for t in project.tracks if t.id != self.track))
