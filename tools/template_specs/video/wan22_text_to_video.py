from .._parts import Wan, save_video

SPEC = {
    "title": "Wan 2.2: text to video (4 steps)",
    "purpose": "A 5-second video from a prompt.",
    "description": "Wan 2.2's 14B model makes 81 frames at 832×480, played at 16 frames a second. Wan 2.2 has two experts: "
                   "one draws the first, noisy steps (the layout and motion) and the other the last ones (the detail). "
                   "A LoRA on each brings the whole video down to 4 steps. Describe the scene, then the movement and "
                   "the camera: \"the camera slowly pushes in\".",
    "tags": ["Video", "Text to Video", "Wan 2.2"],
    "vram": 24,
}


def build(b):
    w = Wan(b, "t2v", "A red fox trots through fresh snow in a pine forest, its breath visible in the cold air. Soft morning light "
                      "through the trees. The camera tracks alongside the fox at its height.")
    with b.stage("Generate"):
        lat = b.add("EmptyHunyuanLatentVideo", title="Size and length", width=832, height=480, length=81, batch_size=1)
        frames = w.sample(b, w.pos, w.neg, lat[0])
    save_video(b, frames, 16)
