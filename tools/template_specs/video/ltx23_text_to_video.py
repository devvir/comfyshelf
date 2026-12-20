from .._ltx import LTX, MODELS, fixed_size  # noqa: F401 - MODELS: their download links
from .._parts import save_video

SPEC = {
    "title": "Text to video with sound (LTX-2.3)",
    "purpose": "A video and its sound, from words.",
    "description": "LTX-2.3 makes the picture and the sound together: voices, the place, music. Describe what happens, how the "
                   "camera moves and what is heard, and put spoken words in quotes. The video is made at half the size, enlarged "
                   "2× by its upscale model and finished at full size, 1280×704 at 24 frames a second. Seconds sets the length.",
    "tags": ["Video", "Text to Video", "LTX-2.3"],
    "vram": 32,
}

PROMPT = 'A lighthouse keeper climbs the spiral stairs with a lantern at night, rain beating on the windows. He reaches the top, opens the hatch and wind rushes in. The camera follows him from below, then rises past him. Sound: rain, wind, his footsteps on iron, a distant foghorn.'


def build(b):
    m = LTX(b, "2.3", PROMPT)
    with b.stage("Size and length"):
        width, height = fixed_size(b)
    frames, sound, fps = m.video(b, width, height)
    save_video(b, frames, fps, sound)
