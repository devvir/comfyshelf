from dataclasses import dataclass, replace

from ..model import Project
from . import Edit


@dataclass(frozen=True)
class RemoveTransition(Edit):
    """Removes a transition: the second clip and everything after it move on, so the clips meet at a cut again."""
    name = "remove_transition"
    label = "Remove transition"
    transition: str

    def change(self, project: Project, ids) -> Project:
        track, t = project.find_transition(self.transition)
        b = track.clip(t.right)
        track = track.shifted(b.start, t.length)
        return project.with_track(replace(track, transitions=tuple(x for x in track.transitions if x.id != t.id)))
