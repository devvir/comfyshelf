from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

WINDOW, OVERLAP = 124, 39  # frames H3 makes at once (about 5 seconds), and those two windows share: both 17 × n + 5
PARTS = 8

SPEC = {
    "title": "Long video with sound (MiniMax H3)",
    "purpose": "A video with its stereo sound, longer than one MiniMax H3 clip, from a picture.",
    "description": "The picture is the first frame. MiniMax H3 makes the whole video and its sound at once, a window of "
                   "about five seconds at a time, each window blended into the next, so there are no seams. Describe the "
                   "whole video in order in one prompt: what happens, the camera and the audio. Choose the number of parts "
                   "in New task: eight make about 30 seconds, seventeen about a minute. Each part adds three and a half seconds. "
                   "The video takes the picture's shape at about 0.4 megapixels and 24 frames a second, in 20 steps.",
    "tags": ["Video", "Image to Video", "Long video", "MiniMax H3"],
    "choose_parts": {"default": PARTS, "min": 1, "max": 17, "first": WINDOW, "step": WINDOW - OVERLAP, "fps": FPS},
    "vram": 32,
}


def build(b, parts: int = PARTS):
    m = H3(b)
    prompt = m.prompt(b, "The person in the picture looks up and smiles, then stands and walks to the window, opens it and leans out "
                         "to watch the street below. Later she turns back, laughing, and sits down with a cup of coffee. The camera "
                         "follows her slowly throughout. Audio: a quiet room, her steps, the street when the window opens, soft music.")
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
    with b.stage("Size and length"):
        img, width, height = m.size(b, img)
        frames = b.add("PrimitiveInt", title="Frames", value=WINDOW + (parts - 1) * (WINDOW - OVERLAP))[0]
        windows = b.add("MiniMaxH3ContextWindows", title="Windows of about 5 seconds", model=m.model, context_length=WINDOW,
                        context_overlap=OVERLAP, fuse_method="pyramid", freenoise=True, split_conds_to_windows=False)[0]
    cond, lat = m.video(b, prompt, width, height, frames, first=img)
    frames, sound = m.sample(b, cond, lat, model=windows)
    save_video(b, frames, FPS, sound)
