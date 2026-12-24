"""What the editor knows of a piece of media: an opaque id, and the facts it was probed for.

The domain never opens media. The id means nothing to it; the host resolves it (`ports.MediaStore`). The facts are
what edits are checked against: how long a source is, whether it has picture and sound.
"""
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

MediaKind = Literal["video", "audio", "image"]


@dataclass(frozen=True)
class SourceFacts:
    kind: MediaKind
    duration: Fraction | None   # seconds; None for a still image, which lasts as long as it is placed for
    rate: Fraction | None       # the source's own frame rate; None for sound or a still image
    width: int = 0
    height: int = 0
    has_audio: bool = False

    @property
    def has_video(self) -> bool:
        return self.kind != "audio"
