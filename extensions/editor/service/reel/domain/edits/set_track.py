from dataclasses import dataclass, replace

from ..model import Project
from . import Edit


@dataclass(frozen=True)
class SetTrack(Edit):
    name = "set_track"
    label = "Change track"
    track: str
    muted: bool | None = None
    hidden: bool | None = None

    def change(self, project: Project, ids) -> Project:
        t = project.track(self.track)
        return project.with_track(replace(t, muted=t.muted if self.muted is None else self.muted,
                                          hidden=t.hidden if self.hidden is None else self.hidden))
