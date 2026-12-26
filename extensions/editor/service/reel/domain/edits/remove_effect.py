from dataclasses import dataclass, replace

from ..errors import EditError
from ..model import Project
from . import Edit


@dataclass(frozen=True)
class RemoveEffect(Edit):
    name = "remove_effect"
    label = "Remove effect"
    clip: str
    effect: str

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        if not any(e.id == self.effect for e in c.effects):
            raise EditError("That effect is not on the clip.")
        clip = replace(c, effects=tuple(e for e in c.effects if e.id != self.effect))
        return project.with_track(track.with_clips([clip if x.id == c.id else x for x in track.clips]))
