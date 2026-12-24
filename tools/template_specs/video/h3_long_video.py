from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from app import prompt_parts

from .._parts import load_image, save_video

WINDOW, OVERLAP = 124, 39  # frames H3 makes at once (about 5 seconds), and those two windows share: both 17 × n + 5
PARTS = 8

SPEC = {
    "title": "Long video with sound (MiniMax H3)",
    "purpose": "A video with its stereo sound, longer than one MiniMax H3 clip, from a picture.",
    "description": "The picture is the first frame. MiniMax H3 makes the whole video and its sound at once, a stretch of "
                   "about five seconds at a time, each blended into the next, so there are no seams. Each stretch is "
                   "made from its own part of the prompt. Write the prompt in parts, each on its own line starting with "
                   "its number: #1, #2 and so on, with what happens, the camera and the audio of that part. New task can "
                   "split a story into parts for you. Choose the number of parts in New task: eight make about 30 "
                   "seconds, seventeen about a minute. Each part adds three and a half seconds. The video takes the "
                   "picture's shape at about 0.4 megapixels and 24 frames a second, in 20 steps.",
    "tags": ["Video", "Image to Video", "Long video", "MiniMax H3"],
    "choose_parts": {"default": PARTS, "min": 1, "max": 17, "first": WINDOW, "step": WINDOW - OVERLAP, "fps": FPS, "written": True},
    "vram": 32,
}


# an example of the most parts there can be: a template of n parts starts with the first n
STORY = [
    "The person in the picture looks up and smiles. Audio: a quiet room.",
    "She puts down what she is holding and stands up. Audio: the chair moves.",
    "She walks slowly to the window. The camera follows her. Audio: her steps.",
    "She opens the window. Audio: the street comes in, cars and voices far away.",
    "She leans out and watches the street below. The wind moves her hair.",
    "She waves at someone down in the street and laughs.",
    "She turns back to the room, still laughing. The camera moves back.",
    "She sits down and picks up a cup of coffee. Audio: soft music starts.",
    "She drinks slowly and looks at the window.",
    "She puts the cup down and picks up a book.",
    "She reads, and turns a page. Audio: the page.",
    "She looks up from the book, as if she heard something.",
    "She stands and goes to the door. The camera follows her.",
    "She opens the door and smiles at who is there. Audio: a greeting.",
    "She steps aside to let them in.",
    "She closes the door and leans on it. Audio: the door closes.",
    "She looks at the camera and smiles. The music ends.",
]


def build(b, parts: int = PARTS):
    m = H3(b)
    prompt = m.prompt(b, prompt_parts.write(STORY[:parts]))
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
    with b.stage("Size and length"):
        img, width, height = m.size(b, img)
        frames = b.add("PrimitiveInt", title="Frames", value=WINDOW + (parts - 1) * (WINDOW - OVERLAP))[0]
        # each window is made from its own part of the prompt (split_conds_to_windows: the window's place in the video
        # says which). Given the whole story, every window would act out the same opening
        windows = b.add("MiniMaxH3ContextWindows", title="Windows of about 5 seconds", model=m.model, context_length=WINDOW,
                        context_overlap=OVERLAP, fuse_method="pyramid", freenoise=True, split_conds_to_windows=parts > 1)[0]
    cond = lat = None
    for k in range(1, parts + 1):
        with b.stage("The parts"):
            part = b.add("RegexExtract", title=f"Part {k}", string=prompt, regex_pattern=prompt_parts.pattern(k), mode="First Group",
                         case_insensitive=False, multiline=False, dotall=True, group_index=1)[0]
            c, latent = m.video(b, part, width, height, frames, first=img)
            lat = lat or latent
            cond = c if cond is None else b.add("ConditioningCombine", title=f"Parts 1 to {k}", conditioning_1=cond, conditioning_2=c)[0]
    frames, sound = m.sample(b, cond, lat, model=windows)
    save_video(b, frames, FPS, sound)
