from dataclasses import dataclass, replace

from .. import transitions
from ..errors import EditError
from ..model import Project
from . import Edit


@dataclass(frozen=True)
class SetTransition(Edit):
    """Changes a transition's kind or length; a longer one pulls the clips after it back to keep the overlap."""
    name = "set_transition"
    label = "Change transition"
    transition: str
    length: int | None = None
    kind: str | None = None

    def change(self, project: Project, ids) -> Project:
        track, t = project.find_transition(self.transition)
        if self.kind:
            transitions.kind(self.kind)
        length = t.length if self.length is None else self.length
        if length < 1:
            raise EditError("A transition must last at least one frame.")
        a, b = track.clip(t.left), track.clip(t.right)
        if length > min(a.length, b.length):
            raise EditError("A transition cannot be longer than either of its clips.")
        changed = replace(t, length=length, kind=self.kind or t.kind)
        track = track.shifted(b.start, t.length - length)
        return project.with_track(replace(track, transitions=tuple(changed if x.id == t.id else x for x in track.transitions)))
