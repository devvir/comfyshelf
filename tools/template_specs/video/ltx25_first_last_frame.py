from .._ltx import LTX, MODELS, NEGATIVE_BETWEEN, picture_size  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

SPEC = {
    "title": "First frame to last frame with sound (LTX-2.5)",
    "purpose": "A video that goes from one picture to another, with its sound.",
    "description": "Give the first and the last frame, and LTX-2.5 makes the motion between them and the sound. It suits a "
                   "camera move between two views, a pose turning into another or a transformation. The video takes the first "
                   "picture's shape at about 1280×720 and 24 frames a second, and the last picture is fitted to it. Seconds sets "
                   "the length.",
    "tags": ["Video", "Image to Video", "LTX-2.5"],
    "vram": 32,
    "applies_to": "images", "menu": "First to last frame (LTX-2.5)",  # Convert to video, with two pictures picked
    "together": {"min": 2, "max": 2, "names": ["First frame", "Last frame"]},
    "tips": {
        "Prompt": "What happens between the two pictures, and how the camera moves.",
        "megapixels": "The size of the video, in millions of pixels. It takes the first picture's shape. A larger video takes much longer.",
        "Negative prompt": "What to keep out of the video.",
        "LTX-2.5 model": "The model that makes the motion and the sound.",
        "Seconds": "The length of the video. A longer one takes longer to make.",
        "Frames per second": "How many frames each second has. 24 looks like film.",
    },
}

PROMPT = 'The camera moves smoothly from the first view to the last, keeping the subject centred. Sound: soft ambient music.'


def build(b):
    m = LTX(b, "2.5", PROMPT, NEGATIVE_BETWEEN)
    with b.stage("Pictures"):
        first, _ = load_image(b, "First frame")
        last, _ = load_image(b, "Last frame")
        first, width, height = picture_size(b, first)
    frames, sound, fps = m.between(b, first, last, width, height)
    save_video(b, frames, fps, sound)
