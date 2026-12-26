from dataclasses import dataclass, field, replace

from .. import effects
from ..errors import EditError
from ..model import Project
from . import Edit


@dataclass(frozen=True)
class SetEffect(Edit):
    """Changes some settings of an effect on a clip; the others keep their values."""
    name = "set_effect"
    label = "Change effect"
    clip: str
    effect: str
    params: dict = field(default_factory=dict)

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        e = next((e for e in c.effects if e.id == self.effect), None)
        if e is None:
            raise EditError("That effect is not on the clip.")
        changed = replace(e, params=effects.kind(e.kind).settle({**e.params, **self.params}))
        clip = replace(c, effects=tuple(changed if x.id == e.id else x for x in c.effects))
        return project.with_track(track.with_clips([clip if x.id == c.id else x for x in track.clips]))
