"""LTX-2.5: fast, with voices and sound, from words or from a first picture. It has no pictures of people to go by, so
who is there is described again in every scene, in the same words."""
from __future__ import annotations

from . import Maker, way, whole
from ._prose import paragraph


def say(r, how: str) -> str:
    text = paragraph(r)
    if len(r.shots) > 1:
        text += " The sound of the place continues across the cuts."
    return text + (" " + ("Music plays softly throughout." if r.movie.get("music") else "There is no music."))


MAKER = Maker(
    "ltx25", "LTX-2.5", 20, "Fast, with voices. People look alike from scene to scene only as far as words go, or from a first picture.",
    (way("Two passes", words="ltx25_text_to_video", still="ltx25_image_to_video"),), say, least=3, best=10, most=20, shots=4, seconds=whole,
    guide="The video model makes 2 to 4 shots at a time, 1 is fine. It needs time for what is said: a line is said whole within one shot. Show what people feel by what their faces and hands do.")
