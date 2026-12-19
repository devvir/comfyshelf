from .._parts import Wan, load_image, save_video, video_size

SPEC = {
    "title": "Longer video in parts (Wan 2.2, 4 steps)",
    "purpose": "A 15-second video, made 5 seconds at a time.",
    "description": "Wan 2.2 makes about 5 seconds at once. Longer videos need far more memory and lose quality. Here the "
                   "video is made in three parts. Each part starts from the last frame of the part before and has its own "
                   "prompt, so the story can move on. The parts are joined into one video of 241 frames, 15 seconds at 16 "
                   "frames a second, in the shape of the first picture. Colours can drift a little from part to part.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "vram": 24,
}

PARTS = [
    "She turns her head toward the window and smiles. The camera slowly pushes in.",
    "She stands up and walks to the window, then rests her hand on the glass. The camera follows her.",
    "She opens the window and the curtains move in the wind. She looks out at the street. The camera stays still.",
]


def build(b):
    w = Wan(b, "i2v", PARTS[0])
    with b.stage("Prompt"):
        prompts = [w.pos] + [b.text(w.clip, p, f"Part {i} prompt") for i, p in enumerate(PARTS[1:], 2)]
    with b.stage("Picture"):
        start, _ = load_image(b, "First frame")
        start, width, height = video_size(b, start)
    video = None
    for i, pos in enumerate(prompts, 1):
        with b.stage(f"Part {i}"):
            v = b.add("WanImageToVideo", title=f"Part {i}: size and length", positive=pos, negative=w.neg, vae=w.vae, start_image=start,
                      width=width, height=height, length=81, batch_size=1)
            frames = w.sample(b, v[0], v[1], v[2])
            start = b.add("ImageFromBatch", title=f"Part {i}: last frame", image=frames, batch_index=-1, length=1)[0]
            if video is None:
                video = frames
            else:  # its first frame is the last one of the part before: left out
                rest = b.add("ImageFromBatch", title=f"Part {i}: without its first frame", image=frames, batch_index=1, length=4096)[0]
                video = b.add("ImageBatch", title=f"Parts 1 to {i}", image1=video, image2=rest)[0]
    save_video(b, video, 16)
