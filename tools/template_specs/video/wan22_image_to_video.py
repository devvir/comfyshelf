from .._parts import Wan, load_image, save_video, video_size

SPEC = {
    "title": "Image to video (Wan 2.2, 4 steps)",
    "purpose": "Bring a still picture to life.",
    "description": "The picture is the first frame, and Wan 2.2's 14B model makes the 80 frames that follow, at 16 "
                   "frames a second. The video takes the shape of the picture, wide or tall, at about 832×480 pixels. Describe what moves and how the camera moves, not what the picture already "
                   "shows. A LoRA on each of Wan's two models brings "
                   "the video down to 4 steps.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "length": {"one_go": 5, "parts": "wan22_long_video_svi"},  # longer: in parts
    "vram": 24,
    "usual": True,  # what a Wan model with no template of its own is used with
}


def build(b):
    w = Wan(b, "i2v", "She turns her head toward the window and smiles; her hair moves slightly. The camera slowly pushes in.")
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
        img, width, height = video_size(b, img)
    with b.stage("Generate"):
        v = b.add("WanImageToVideo", title="Size and length", positive=w.pos, negative=w.neg, vae=w.vae, start_image=img,
                  width=width, height=height, length=81, batch_size=1)
        frames = w.sample(b, v[0], v[1], v[2])
    save_video(b, frames, 16)
