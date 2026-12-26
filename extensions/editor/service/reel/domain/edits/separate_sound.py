from dataclasses import dataclass, replace

from .. import effects
from ..errors import EditError
from ..model import Project, Track
from . import Edit


@dataclass(frozen=True)
class SeparateSound(Edit):
    """Puts a video clip's sound on an audio track, at the same place, as a clip of its own, and mutes the video. It goes on
    the first audio track with room for it, or on a new one."""
    name = "separate_sound"
    label = "Separate the sound"
    clip: str
    id: str | None = None

    def change(self, project: Project, ids) -> Project:
        track, c = project.find(self.clip)
        if track.kind != "video" or not c.facts.has_audio or c.silent or c.held:
            raise EditError("This clip has no sound to separate.")
        project = project.with_track(track.with_clips([replace(c, silent=True) if x.id == c.id else x for x in track.clips]))
        free = next((t for t in project.tracks if t.kind == "audio" and not any(x.start < c.end and x.end > c.start for x in t.clips)), None)
        if free is None:
            free = Track(ids.new("track"), "audio")
            project = replace(project, tracks=(*project.tracks, free))
        heard = tuple(replace(e, id=ids.new("fx")) for e in c.effects if effects.kind(e.kind).applies_to != "video")
        return project.with_track(free.with_clips([*free.clips, replace(c, id=self.id or ids.new("clip"), effects=heard)]))
