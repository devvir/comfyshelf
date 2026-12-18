from .._parts import Wan, load_image, save_video

SPEC = {
    "title": "Wan 2.2: image to video (4 steps)",
    "purpose": "Bring a still picture to life.",
    "description": "The picture is the first frame; Wan 2.2's 14B model makes the 81 frames that follow, at 832×480 and 16 "
                   "frames a second. Describe what moves and how the camera moves, not what the picture already shows. "
                   "Pictures with the same shape as the video (wide) work best. A LoRA on each of Wan's two experts "
                   "brings the video down to 4 steps.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "vram": 24,
}


def build(b):
    w = Wan(b, "i2v", "She turns her head toward the window and smiles; her hair moves slightly. The camera slowly pushes in.")
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
    with b.stage("Generate"):
        v = b.add("WanImageToVideo", title="Size and length", positive=w.pos, negative=w.neg, vae=w.vae, start_image=img,
                  width=832, height=480, length=81, batch_size=1)
        frames = w.sample(b, v[0], v[1], v[2])
    save_video(b, frames, 16)
