from .._ltx import LTX, MODELS, picture_size  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

SPEC = {
    "title": "Image to video with sound (LTX-2.5)",
    "purpose": "Bring a still picture to life, with its sound.",
    "description": "The picture is the first frame. LTX-2.5 makes the motion and the sound together: voices, the place, music. "
                   "Describe what moves, how the camera moves and what is heard, and put spoken words in quotes. The video takes "
                   "the picture's shape at about 1280×720 and 24 frames a second. It is made at half the size, enlarged 2× by its "
                   "upscale model and finished at full size. Seconds sets the length.",
    "tags": ["Video", "Image to Video", "LTX-2.5"],
    "length": {"one_go": 10, "parts": "ltx25_long_video"},  # longer: in parts
    "vram": 32,
}

PROMPT = 'She turns her head toward the window and smiles, then says softly: "It\'s finally snowing." Her hair moves slightly. The camera slowly pushes in. Sound: a quiet room, her voice, faint wind outside.'


def build(b):
    m = LTX(b, "2.5", PROMPT)
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
        img, width, height = picture_size(b, img)
    frames, sound, fps = m.video(b, width, height, picture=img)
    save_video(b, frames, fps, sound)
