"""Wan 2.2: fine motion, no sound and no cuts. Each scene is one shot of up to five seconds."""
from __future__ import annotations

from . import Maker, way
from ._prose import paragraph


def say(r, how: str) -> str:
    return paragraph(r, speaks=False, cuts=False)


def frames(s: float) -> dict:
    """16 frames a second, four at a time and one."""
    return {"length": min(81, 4 * round(s * 4) + 1)}


MAKER = Maker(
    "wan22", "Wan 2.2", 30, "Fine motion, without sound. Each scene is one shot of up to 5 seconds.",
    (way("4 steps", words="wan22_text_to_video", still="wan22_image_to_video"),), say, least=2, best=5, most=5, shots=1, speaks=False, seconds=frames,
    guide="The video model makes one shot of 2 to 5 seconds at a time, without any sound. Every scene is ONE shot. Tell the story with what can be seen: nobody is heard, so what matters is a gesture, a look, a thing.")
