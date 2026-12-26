from dataclasses import dataclass, replace

from ..errors import EditError
from ..model import Project
from . import Edit


@dataclass(frozen=True)
class Shift(Edit):
    """Moves several clips by the same number of frames, each on its own track. A transition between two of them stays."""
    name = "shift"
    label = "Move"
    clips: tuple[str, ...]
    by: int

    def change(self, project: Project, ids) -> Project:
        moved = set(self.clips)
        if not moved:
            raise EditError("Choose at least one clip.")
        for c in moved:
            project.find(c)
        tracks = []
        for t in project.tracks:
            kept = tuple(x for x in t.transitions if (x.left in moved) == (x.right in moved))
            tracks.append(replace(t, transitions=kept).with_clips([replace(c, start=c.start + self.by) if c.id in moved else c for c in t.clips]))
        return replace(project, tracks=tuple(tracks))
