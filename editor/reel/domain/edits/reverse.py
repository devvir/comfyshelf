from dataclasses import dataclass, replace

from ..errors import EditError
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
        if c.held:
            raise EditError("A held frame shows one moment, so it cannot be reversed.")
        return project.with_track(track.with_clips([replace(c, reversed=not c.reversed) if x.id == c.id else x for x in track.clips]))
