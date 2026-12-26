from dataclasses import dataclass, replace

from ..model import Project
from . import Edit
from ._common import without_transitions


@dataclass(frozen=True)
class Move(Edit):
    """Moves a clip to a frame, on its track or another; its transitions are removed. Nothing else moves."""
    name = "move"
    label = "Move"
    clip: str
    start: int
    track: str | None = None   # the clip's own track by default

    def change(self, project: Project, ids) -> Project:
        source, c = project.find(self.clip)
        source = without_transitions(source, c.id)
        project = project.with_track(source.with_clips([x for x in source.clips if x.id != c.id]))
        target = project.track(self.track or source.id)
        return project.with_track(target.with_clips(list(target.clips) + [replace(c, start=self.start)]))
