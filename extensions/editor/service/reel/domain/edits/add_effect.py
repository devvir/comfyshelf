from dataclasses import dataclass, field, replace

from .. import effects
from ..model import Effect, Project
from . import Edit


@dataclass(frozen=True)
class AddEffect(Edit):
    """Adds an effect to a clip, after its other effects. Settings not given take their defaults."""
    name = "add_effect"
    label = "Add effect"
    clip: str
    kind: str
    params: dict = field(default_factory=dict)
    id: str | None = None

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        e = Effect(id=self.id or ids.new("fx"), kind=self.kind, params=effects.kind(self.kind).settle(dict(self.params)))
        changed = replace(c, effects=c.effects + (e,))
        return project.with_track(track.with_clips([changed if x.id == c.id else x for x in track.clips]))
