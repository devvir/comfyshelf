from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from .._parts import helper_model, load_image, save_video, story_parts

WINDOW, OVERLAP = 124, 39  # frames H3 makes at once (about 5 seconds), and those two windows share: both 17 × n + 5
PARTS = 8

SPEC = {
    "title": "Long video with sound (MiniMax H3)",
    "purpose": "A video with its stereo sound, longer than one MiniMax H3 clip, from a picture.",
    "description": "The picture is the first frame. Write the whole story once, in order: what happens, the camera and the "
                   "audio. The prompt helper splits it into one part for each stretch of the video, and MiniMax H3 makes "
                   "the whole video and its sound at once, each stretch from its own part of the story and blended into "
                   "the next, so there are no seams. Choose the number of parts in New task: eight make about 30 seconds, "
                   "seventeen about a minute. Each part adds three and a half seconds, so a story needs enough parts for "
                   "what happens in it. The video takes the picture's shape at about 0.4 megapixels and 24 frames a "
                   "second, in 20 steps. The split shows on the canvas.",
    "tags": ["Video", "Image to Video", "Long video", "Prompt helper", "MiniMax H3"],
    "choose_parts": {"default": PARTS, "min": 1, "max": 17, "first": WINDOW, "step": WINDOW - OVERLAP, "fps": FPS},
    "vram": 32,
}


def build(b, parts: int = PARTS):
    m = H3(b)
    story = m.prompt(b, "The person in the picture looks up and smiles, then stands and walks to the window, opens it and leans out "
                        "to watch the street below. Later she turns back, laughing, and sits down with a cup of coffee. The camera "
                        "follows her slowly throughout. Audio: a quiet room, her steps, the street when the window opens, soft music.")
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
    with b.stage("Size and length"):
        img, width, height = m.size(b, img)
        frames = b.add("PrimitiveInt", title="Frames", value=WINDOW + (parts - 1) * (WINDOW - OVERLAP))[0]
        # each window is made from its own part of the story (split_conds_to_windows: the window's place in the video
        # says which). Given the whole story, every window would act out the same opening
        windows = b.add("MiniMaxH3ContextWindows", title="Windows of about 5 seconds", model=m.model, context_length=WINDOW,
                        context_overlap=OVERLAP, fuse_method="pyramid", freenoise=True, split_conds_to_windows=parts > 1)[0]
    told = story_parts(b, helper_model(b), story, parts) if parts > 1 else [story]
    cond = lat = None
    for k, part in enumerate(told, 1):
        with b.stage("The parts"):
            c, latent = m.video(b, part, width, height, frames, first=img)
            lat = lat or latent
            cond = c if cond is None else b.add("ConditioningCombine", title=f"Parts 1 to {k}", conditioning_1=cond, conditioning_2=c)[0]
    frames, sound = m.sample(b, cond, lat, model=windows)
    save_video(b, frames, FPS, sound)
