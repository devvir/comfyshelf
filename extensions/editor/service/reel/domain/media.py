"""What the editor knows of a piece of media: an opaque id, and the facts it was probed for.

The domain never opens media. The id means nothing to it; the host resolves it (`ports.MediaStore`), except a plain
colour, which is no file: what a title stands on. The facts are
what edits are checked against: how long a source is, whether it has picture and sound.
"""
import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

COLOUR = re.compile(r"color:(#[0-9a-f]{6}(?:[0-9a-f]{2})?)")  # a plain colour as media: "color:#rrggbb", or with how solid it is ("#rrggbbaa")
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


def colour_of(media: str) -> str | None:
    """The colour a piece of media is, when it is one and no file ("#rrggbb" or "#rrggbbaa")."""
    m = COLOUR.fullmatch(media)
    return m[1] if m else None


PLAIN = SourceFacts("image", None, None)  # what is known of a colour: it is seen for as long as it is placed for
