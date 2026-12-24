from dataclasses import dataclass, replace

from .. import effects
from ..errors import EditError
from ..model import Project
from . import Edit


@dataclass(frozen=True)
class Join(Edit):
    """Makes one clip of two that follow each other and continue the same source, undoing a split."""
    name = "join"
    label = "Join"
    left: str
    right: str

    def change(self, project: Project, ids) -> Project:
        track, a = project.find(self.left)
        b = track.clip(self.right)
        if b is None or b.start != a.end or track.transition_between(a.id, b.id):
            raise EditError("Only two clips side by side, with no transition between them, can be joined.")
        r = project.rate
        continues = b.source_in == a.source_out(r) if not a.reversed else a.source_in == b.source_out(r)
        if (a.media, a.speed, a.reversed) != (b.media, b.speed, b.reversed) or not continues:
            raise EditError("Only parts that continue the same source at the same speed can be joined.")
        if [(e.id, e.kind) for e in a.effects] != [(e.id, e.kind) for e in b.effects]:
            raise EditError("The two parts have different effects.")
        joined_fx = []
        for ea, eb in zip(a.effects, b.effects):
            params = effects.kind(ea.kind).joined(dict(ea.params), dict(eb.params), a.length / (a.length + b.length))
            if params is None:
                raise EditError("The two parts have different effect settings.")
            joined_fx.append(replace(ea, params=params))
        one = replace(a, length=a.length + b.length, source_in=min(a.source_in, b.source_in), effects=tuple(joined_fx))
        transitions = tuple(replace(t, left=a.id) if t.left == b.id else t for t in track.transitions)
        track = replace(track, transitions=transitions)
        return project.with_track(track.with_clips([one if x.id == a.id else x for x in track.clips if x.id != b.id]))
