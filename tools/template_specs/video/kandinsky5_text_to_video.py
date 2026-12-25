from .._kandinsky import MODELS, video  # noqa: F401 - MODELS: their download links
from .._parts import save_video

SPEC = {
    "title": "Text to video (Kandinsky 5, 16 steps)",
    "purpose": "A video from words, with a small model.",
    "description": "Kandinsky 5 Lite is a small 2B model that reads prompts in English or Russian. It makes 121 frames, 5 seconds at "
                   "24 frames a second, at 768×512, in 16 steps. Describe the light, the shot and the scene, then what moves.",
    "tags": ["Video", "Text to Video", "Kandinsky 5"],
    "vram": 16,
}

PROMPT = ("Soft light, medium close-up, dusk, warm tones. A woman with curly brown hair stands by a window and turns to look "
          "outside as the curtains move in the breeze. The camera slowly pushes in.")


def build(b):
    save_video(b, video(b, "t2v", PROMPT), 24)
