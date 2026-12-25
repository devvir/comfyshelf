from .._parts import Wan, save_video

SPEC = {
    "title": "Text to video (Wan 2.2, 4 steps)",
    "purpose": "A 5-second video from a prompt.",
    "description": "Wan 2.2's 14B model makes 81 frames at 832×480, played at 16 frames a second. Wan 2.2 has two "
                   "models. One draws the first, noisy steps, which set the layout and the motion, and the other draws "
                   "the detail. A LoRA on each brings the whole video down to 4 steps. Describe the scene, then the "
                   "movement, then the camera, such as \"the camera slowly pushes in\".",
    "tags": ["Video", "Text to Video", "Wan 2.2"],
    "vram": 24,
    "usual": True,  # what a Wan model with no template of its own is used with
}


def build(b):
    w = Wan(b, "t2v", "A red fox trots through fresh snow in a pine forest, its breath visible in the cold air. Soft morning light "
                      "through the trees. The camera tracks alongside the fox at its height.")
    with b.stage("Generate"):
        lat = b.add("EmptyHunyuanLatentVideo", title="Size and length", width=832, height=480, length=81, batch_size=1)
        frames = w.sample(b, w.pos, w.neg, lat[0])
    save_video(b, frames, 16)
