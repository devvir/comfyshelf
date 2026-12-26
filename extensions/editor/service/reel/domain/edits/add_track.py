from dataclasses import dataclass, replace

from ..model import Project, Track, TrackKind
from . import Edit


@dataclass(frozen=True)
class AddTrack(Edit):
    name = "add_track"
    label = "Add track"
    kind: TrackKind = "video"
    at: int | None = None       # its place in the list, bottom first; the top by default
    id: str | None = None

    def change(self, project: Project, ids) -> Project:
        tracks = list(project.tracks)
        tracks.insert(len(tracks) if self.at is None else max(0, min(self.at, len(tracks))), Track(id=self.id or ids.new("track"), kind=self.kind))
        return replace(project, tracks=tuple(tracks))
