from dataclasses import dataclass, replace

from .. import transitions
from ..errors import EditError
from ..model import Project, Transition
from . import Edit


@dataclass(frozen=True)
class AddTransition(Edit):
    """Blends a clip into the one right after it. The second clip moves back to overlap the first by the
    transition's length, and everything after it on the track moves back with it."""
    name = "add_transition"
    label = "Add transition"
    left: str
    right: str
    length: int
    kind: str = "dissolve"
    id: str | None = None

    def change(self, project: Project, ids) -> Project:
        transitions.kind(self.kind)
        track, a = project.find(self.left)
        b = track.clip(self.right)
        if b is None or b.start != a.end:
            raise EditError("A transition joins a clip to the one right after it on the same track, with no gap between them.")
        if self.length < 1:
            raise EditError("A transition must last at least one frame.")
        if self.length > min(a.length, b.length):
            raise EditError("A transition cannot be longer than either of its clips.")
        t = Transition(id=self.id or ids.new("transition"), left=a.id, right=b.id, length=self.length, kind=self.kind)
        track = replace(track.shifted(b.start, -self.length), transitions=track.transitions + (t,))
        return project.with_track(track)
