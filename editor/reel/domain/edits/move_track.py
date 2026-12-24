from dataclasses import dataclass, replace

from ..model import Project
from . import Edit


@dataclass(frozen=True)
class MoveTrack(Edit):
    name = "move_track"
    label = "Move track"
    track: str
    to: int     # its new place in the list, bottom first

    def change(self, project: Project, ids) -> Project:
        t = project.track(self.track)
        rest = [x for x in project.tracks if x.id != self.track]
        rest.insert(max(0, min(self.to, len(rest))), t)
        return replace(project, tracks=tuple(rest))
