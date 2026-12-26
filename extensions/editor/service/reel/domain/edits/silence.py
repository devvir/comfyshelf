from dataclasses import dataclass, replace

from ..errors import EditError
from ..model import Project
from . import Edit


@dataclass(frozen=True)
class Silence(Edit):
    """Turns a clip's own sound off, or on again."""
    name = "silence"
    label = "Mute"
    clip: str
    silent: bool = True

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        if not c.facts.has_audio:
            raise EditError("This clip has no sound.")
        return project.with_track(track.with_clips([replace(c, silent=self.silent) if x.id == c.id else x for x in track.clips]))
