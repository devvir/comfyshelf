from .._hunyuan import MODELS, Hunyuan  # noqa: F401 - MODELS: their download links
from .._parts import save_video

SPEC = {
    "title": "Text to video (HunyuanVideo 1.5)",
    "purpose": "A video from words.",
    "description": "HunyuanVideo 1.5 is a smaller model that follows long, detailed prompts well. It makes 121 frames, 5 seconds at 24 "
                   "frames a second, at 1280×720, in 20 steps. Describe the scene, what moves and how the camera moves.",
    "tags": ["Video", "Text to Video", "HunyuanVideo 1.5"],
    "vram": 24,
}

PROMPT = 'A paper airplane released from the top of a skyscraper glides between the buildings, crosses the traffic below and spirals upward into the evening light. The camera follows right behind it.'


def build(b):
    m = Hunyuan(b, "t2v", PROMPT)
    video, width, height = m.text_to_video(b)
    save_video(b, m.decode(b, video), 24)
