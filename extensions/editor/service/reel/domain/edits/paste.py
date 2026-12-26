from dataclasses import dataclass, replace

from ..errors import EditError
from ..model import Clip, Project
from . import Edit
from ._common import split_at


@dataclass(frozen=True)
class Copied:
    """A clip as it was copied, and the track it goes on."""
    track: str
    clip: Clip


@dataclass(frozen=True)
class Paste(Edit):
    """Puts copies of clips at a frame, as far apart as they were, with their speed and effects. On a track where something is
    in the way, everything from that frame moves later to make room. They are whole clips and not ids: what was copied can be
    gone by now, or be another project's."""
    name = "paste"
    label = "Paste"
    clips: tuple[Copied, ...]
    at: int = 0

    def change(self, project: Project, ids) -> Project:
        if not self.clips:
            raise EditError("Nothing was copied.")
        first = min(x.clip.start for x in self.clips)
        for track_id in dict.fromkeys(x.track for x in self.clips):
            track, put, end = project.track(track_id), [], 0
            for c in sorted((x.clip for x in self.clips if x.track == track_id), key=lambda c: c.start):
                start = max(self.at + c.start - first, end)  # (two that a transition blended follow each other)
                effects = tuple(replace(e, id=ids.new("fx")) for e in c.effects)
                put.append(replace(c, id=c.id if all(t.clip(c.id) is None for t in project.tracks) else ids.new("clip"), start=start, effects=effects))
                end = put[-1].end
            if any(c.start < end and c.end > put[0].start for c in track.clips):
                track = split_at(track, put[0].start, project.rate, ids).shifted(put[0].start, end - put[0].start)
            project = project.with_track(track.with_clips([*track.clips, *put]))
        return project
