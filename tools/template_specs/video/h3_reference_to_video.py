from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

SPEC = {
    "title": 'Characters from pictures to video (MiniMax H3)',
    "purpose": 'A new scene with the people or things in your pictures.',
    "description": "Give pictures of the characters, objects or places, and describe a new scene with them. Call them by their pictures in the prompt: the man from picture 1, the woman from picture 2. MiniMax H3's reference model keeps how they look and makes the video and its sound. The video is 864×480 at 24 frames a second, in 20 steps. Seconds sets the length.",
    "tags": ["Video", 'Image to Video', "MiniMax H3"],
    "vram": 32,
}


def build(b):
    m = H3(b, "minimax_h3_ref2va_pruned_int8_convrot.safetensors", "MiniMax H3 reference model")
    prompt = m.prompt(b, 'The man from picture 1 and the woman from picture 2 sit across a small table in a cafe. He slides a gift box toward her; she opens it and laughs. The camera moves from a wide shot to a close-up of her face. Audio: soft jazz, cups clinking.')
    with b.stage("Pictures"):
        one, _ = load_image(b, "Picture 1")
        two, _ = load_image(b, "Picture 2")
    with b.stage("Size and length"):
        _, width, height = m.size(b)
        frames = m.length(b)
    cond, lat = m.references(b, prompt, width, height, frames, [one, two])
    frames, sound = m.sample(b, cond, lat)
    save_video(b, frames, FPS, sound)
