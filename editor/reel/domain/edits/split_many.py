from dataclasses import dataclass

from ..model import Project
from . import Edit
from ._common import with_parts


@dataclass(frozen=True)
class SplitMany(Edit):
    """Cuts a clip at several frames at once, such as at every change of shot."""
    name = "split_many"
    label = "Split at shots"
    clip: str
    at: tuple[int, ...]

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        for frame in sorted(set(f for f in self.at if c.start < f < c.end), reverse=True):
            left, right = c.cut(frame, project.rate, c.id, ids.new("clip"))
            track = with_parts(track, c, left, right)
            c = left
        return project.with_track(track)
