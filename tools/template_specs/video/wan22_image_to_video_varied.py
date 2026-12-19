from .._parts import Wan, load_image, save_video, video_size

SPEC = {
    "title": "Image to video, more variety (Wan 2.2)",
    "purpose": "Bring a still picture to life, with videos that differ from seed to seed and follow the prompt closer.",
    "description": "The 4-step speed-up makes the same video for almost every seed and leaves out parts of the prompt, "
                   "because the motion is decided in the first steps and the speed-up rushes them. Here the first 2 of 8 "
                   "steps run without it and with real guidance, so the seed and the prompt shape the motion again, and "
                   "the negative prompt counts. The rest runs sped up, so a video takes about twice as long as the "
                   "4-step template, not ten times. The picture is the first frame of 81, at 16 frames a second, and "
                   "the video takes its shape. Describe one action and the camera, not what the picture already shows. For more variety "
                   "still, give the first sampler 3 steps or a higher shift (8 on the three model nodes).",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "vram": 24,
}


def build(b):
    w = Wan(b, "i2v", "She turns her head toward the window and smiles; her hair moves slightly. The camera slowly pushes in.",
            full_high=True)
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
        img, width, height = video_size(b, img)
    with b.stage("Generate"):
        v = b.add("WanImageToVideo", title="Size and length", positive=w.pos, negative=w.neg, vae=w.vae, start_image=img,
                  width=width, height=height, length=81, batch_size=1)
        frames = w.sample_varied(b, v[0], v[1], v[2])
    save_video(b, frames, 16)
