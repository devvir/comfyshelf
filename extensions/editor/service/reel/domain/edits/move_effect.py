from dataclasses import dataclass, replace

from ..errors import EditError
from ..model import Project
from . import Edit


@dataclass(frozen=True)
class MoveEffect(Edit):
    """Changes the order a clip's effects are applied in (the first is applied first)."""
    name = "move_effect"
    label = "Reorder effects"
    clip: str
    effect: str
    to: int

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        e = next((e for e in c.effects if e.id == self.effect), None)
        if e is None:
            raise EditError("That effect is not on the clip.")
        rest = [x for x in c.effects if x.id != e.id]
        rest.insert(max(0, min(self.to, len(rest))), e)
        clip = replace(c, effects=tuple(rest))
        return project.with_track(track.with_clips([clip if x.id == c.id else x for x in track.clips]))
