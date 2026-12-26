"""HunyuanVideo 1.5: one shot at a time, without sound."""
from __future__ import annotations

from . import Maker, way
from ._prose import paragraph


def say(r, how: str) -> str:
    return paragraph(r, speaks=False, cuts=False)


def frames(s: float) -> dict:
    """24 frames a second, four at a time and one."""
    return {"length": min(121, 4 * round(s * 6) + 1)}


MAKER = Maker(
    "hunyuan15", "HunyuanVideo 1.5", 40, "Natural movement, without sound. Each scene is one shot of up to 5 seconds.",
    (way("720p", words="hunyuan15_text_to_video", still="hunyuan15_image_to_video"),
     way("1080p", words="hunyuan15_text_to_video_1080p", still="hunyuan15_image_to_video_1080p")), say, least=2, best=5, most=5, shots=1, speaks=False, seconds=frames,
    guide="The video model makes one shot of 2 to 5 seconds at a time, without any sound. Every scene is ONE shot. Tell the story with what can be seen.")
