from dataclasses import dataclass

from ..model import Project
from . import Edit
from ._common import with_parts


@dataclass(frozen=True)
class Split(Edit):
    """Cuts a clip in two at a frame. The first part keeps the clip's id."""
    name = "split"
    label = "Split"
    clip: str
    at: int
    id: str | None = None     # for the second part

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        left, right = c.cut(self.at, project.rate, c.id, self.id or ids.new("clip"))
        return project.with_track(with_parts(track, c, left, right))
