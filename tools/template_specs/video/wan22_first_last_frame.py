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
    "applies_to": "images", "menu": "First to last frame (Wan 2.2)",  # Convert to video, with two pictures picked
    "together": {"min": 2, "max": 2, "names": ["First frame", "Last frame"]},
    "tips": {
        "Prompt": "What happens between the two pictures, and how the camera moves.",
        "megapixels": "The size of the video, in millions of pixels. It takes the first picture's shape. A larger video takes much longer.",
        "Wan high-noise model": "The Wan 2.2 model that lays out the motion.",
        "Wan low-noise model": "The Wan 2.2 model that draws the detail. It is a pair with the high-noise one.",
        "length": "The number of frames, at 16 a second. 81 is 5 seconds, which is what Wan was made for.",
    },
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
