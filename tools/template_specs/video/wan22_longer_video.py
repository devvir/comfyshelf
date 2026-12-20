from .._parts import Wan, in_parts, load_image, save_video, video_size

SPEC = {
    "title": "Longer video in parts (Wan 2.2, 4 steps)",
    "purpose": "A 15-second video, made 5 seconds at a time.",
    "description": "Wan 2.2 makes about 5 seconds at once. Longer videos need far more memory and lose quality. Here the "
                   "video is made in three parts. Each part starts from the last frame of the part before and has its own "
                   "prompt, so the story can move on. The parts are joined into one video of 241 frames, 15 seconds at 16 "
                   "frames a second, in the shape of the first picture. Each part's colours are matched to the first picture's, so "
                   "they do not drift from part to part. When the story moves to other light, lower colour strength.",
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
    video = in_parts(b, w, prompts, start, width, height)
    save_video(b, video, 16)
