from dataclasses import dataclass, replace

from ..errors import EditError
from ..model import Project
from . import Edit
from ._common import without_transitions


@dataclass(frozen=True)
class Delete(Edit):
    """Removes clips. With ripple, what followed each one on its track moves back to close the gap."""
    name = "delete"
    label = "Delete"
    clips: tuple[str, ...]
    ripple: bool = False

    def change(self, project: Project, ids) -> Project:
        if not self.clips:
            raise EditError("Choose at least one clip.")
        for clip_id in self.clips:
            project.find(clip_id)
        gone = set(self.clips)
        tracks = []
        for track in project.tracks:
            for c in sorted((c for c in track.clips if c.id in gone), key=lambda c: c.start, reverse=True):
                track = without_transitions(track, c.id)
                rest = [x for x in track.clips if x.id != c.id]
                track = track.with_clips(rest)
                if self.ripple:  # close the part of the timeline only this clip held
                    before = max((x.end for x in rest if x.start < c.start), default=c.start)
                    after = min((x.start for x in rest if x.start >= c.start), default=c.end)
                    h0, h1 = max(c.start, before), min(c.end, after)
                    if h1 > h0:
                        track = track.shifted(h1, h0 - h1)
            tracks.append(track)
        return replace(project, tracks=tuple(tracks))
