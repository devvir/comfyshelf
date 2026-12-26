from dataclasses import dataclass, replace
from fractions import Fraction

from ..model import Project
from ..time import frames, seconds
from . import Edit


@dataclass(frozen=True)
class SetFormat(Edit):
    """Changes the project's picture size or frame rate. At a new rate every clip keeps its time, to the nearest frame."""
    name = "set_format"
    label = "Change format"
    width: int | None = None
    height: int | None = None
    rate: Fraction | None = None

    def change(self, project: Project, ids) -> Project:
        old, new = project.rate, self.rate or project.rate
        if new != old:
            def at(n: int) -> int:
                return frames(seconds(n, old), new)
            tracks = []
            for t in project.tracks:  # ends are mapped too, so neighbours that met still meet
                clips = {c.id: replace(c, start=at(c.start), length=at(c.end) - at(c.start)) for c in t.clips}
                joins = tuple(replace(x, length=clips[x.left].end - clips[x.right].start) for x in t.transitions)
                tracks.append(replace(t, clips=tuple(clips.values()), transitions=joins))
            project = replace(project, tracks=tuple(tracks), rate=new)
        return replace(project, width=self.width or project.width, height=self.height or project.height)
