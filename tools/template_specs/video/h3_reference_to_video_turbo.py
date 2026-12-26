from . import h3_reference_to_video as base
from .._h3 import MODELS  # noqa: F401 - their download links

SPEC = {
    **base.SPEC,
    "title": "Characters from pictures to video, 8 steps (MiniMax H3)",
    "purpose": "A new scene with the people or things in your pictures, in less than half the time.",
    "description": "Give up to nine pictures of the characters, objects or places, and describe a new scene with them. Call each one by its "
                   "picture's tag in the prompt: the man in <Picture 1>, the cafe in <Picture 2>. LightX2V's Turbo LoRA makes the video and its "
                   "sound with MiniMax H3's reference model in 8 steps instead of 20. The motion and the sound can be a little softer. The video is "
                   "864×480 at 24 frames a second. Seconds sets the length.",
    "menu": "Characters in a new scene (MiniMax H3, 8 steps)",
}


def build(b, pictures=2, alone=()):
    base.build(b, pictures, turbo=True, alone=alone)
