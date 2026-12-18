from .._parts import Wan, load_image, save_video

SPEC = {
    "title": "Wan 2.2: from a first frame to a last frame (4 steps)",
    "purpose": "A video that goes from one picture to another.",
    "description": "Give the first and the last frame; Wan 2.2's 14B model fills in the motion between them: 81 frames at "
                   "832×480, 16 frames a second. Good for transformations, a pose to another pose, or a camera move "
                   "between two views of the same scene. The two pictures should share the scene and the shape.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "vram": 24,
}


def build(b):
    w = Wan(b, "i2v", "The flower bud slowly opens into a full bloom; petals unfold one by one. Static camera, soft light.")
    with b.stage("Pictures"):
        first, _ = load_image(b, "First frame")
        last, _ = load_image(b, "Last frame")
    with b.stage("Generate"):
        v = b.add("WanFirstLastFrameToVideo", title="Size and length", positive=w.pos, negative=w.neg, vae=w.vae,
                  start_image=first, end_image=last, width=832, height=480, length=81, batch_size=1)
        frames = w.sample(b, v[0], v[1], v[2])
    save_video(b, frames, 16)
