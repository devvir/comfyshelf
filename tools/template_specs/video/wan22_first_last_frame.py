from .._parts import Wan, load_image, save_video, video_size

SPEC = {
    "title": "First frame to last frame (Wan 2.2, 4 steps)",
    "purpose": "A video that goes from one picture to another.",
    "description": "Give the first and the last frame, and Wan 2.2's 14B model makes the motion between them. The video "
                   "has 81 frames, played at 16 frames a second, in the shape of the first picture. "
                   "Both pictures should have the same shape. It suits transformations, a pose turning "
                   "into another pose, or a camera move between two views of one scene. The two pictures should show the "
                   "same scene.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "vram": 24,
}


def build(b):
    w = Wan(b, "i2v", "The flower bud slowly opens into a full bloom; petals unfold one by one. Static camera, soft light.")
    with b.stage("Pictures"):
        first, _ = load_image(b, "First frame")
        first, width, height = video_size(b, first)
        last, _ = load_image(b, "Last frame")
    with b.stage("Generate"):
        v = b.add("WanFirstLastFrameToVideo", title="Size and length", positive=w.pos, negative=w.neg, vae=w.vae,
                  start_image=first, end_image=last, width=width, height=height, length=81, batch_size=1)
        frames = w.sample(b, v[0], v[1], v[2])
    save_video(b, frames, 16)
