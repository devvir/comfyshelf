from .._kandinsky import MODELS, video  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

SPEC = {
    "title": "Image to video (Kandinsky 5, 50 steps)",
    "purpose": "Bring a still picture to life, with a small model.",
    "description": "The picture is the first frame, and Kandinsky 5 Lite, a small 2B model that reads prompts in English or Russian, "
                   "makes 121 frames, 5 seconds at 24 frames a second, in 50 steps. The video takes the picture's shape at about "
                   "768×512. It is slow for its size: every one of the 50 steps is worked out twice, and there is no faster version of the model. "
                   "Wan 2.2 and FastH3 take 4 and 8 steps. Describe what moves and how the camera moves.",
    "tags": ["Video", "Image to Video", "Kandinsky 5"],
    "vram": 16,
}

PROMPT = "The camera glides slowly forward. The flowers sway gently in the mist and open one by one, sparkling in the light."


def build(b):
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
    save_video(b, video(b, "i2v", PROMPT, img), 24)
