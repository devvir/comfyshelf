from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

SPEC = {
    "title": 'Image to video with sound (MiniMax H3)',
    "purpose": 'Bring a still picture to life, with its stereo sound.',
    "description": "The picture is the first frame, and MiniMax H3 makes the motion and the sound together. Describe what happens in order, the camera and the audio, not what the picture already shows. The video takes the picture's shape at about 0.4 megapixels and 24 frames a second, in 20 steps. Seconds sets the length, 5 to 15 seconds.",
    "tags": ["Video", 'Image to Video', "MiniMax H3"],
    "length": {"one_go": 15, "parts": "h3_long_video"},  # longer: in parts
    "vram": 32,
}


def build(b):
    m = H3(b)
    prompt = m.prompt(b, 'The person in the picture looks up, smiles and waves at someone off screen. The camera pushes in slowly. Audio: a busy cafe, cheerful chatter.')
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
    with b.stage("Size and length"):
        img, width, height = m.size(b, img)
        frames = m.length(b)
    cond, lat = m.video(b, prompt, width, height, frames, first=img)
    frames, sound = m.sample(b, cond, lat)
    save_video(b, frames, FPS, sound)
