from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from .._parts import save_video

SPEC = {
    "title": 'Text to video with sound (MiniMax H3)',
    "purpose": 'A video and its stereo sound, from words.',
    "description": 'MiniMax H3 makes the picture and the sound together, from a detailed description: the scene, what happens in order, the camera, and the audio. It can cut between shots in one video. The video is 864×480 at 24 frames a second, in 20 steps. Seconds sets the length, 5 to 15 seconds.',
    "tags": ["Video", 'Text to Video', "MiniMax H3"],
    "vram": 32,
}


def build(b):
    m = H3(b)
    prompt = m.prompt(b, 'A street musician plays a trumpet on a rainy night street in a big city, neon signs reflecting in the puddles. People with umbrellas pass by; one stops to listen. The camera slowly circles him. Audio: the trumpet melody, rain, distant traffic.')
    with b.stage("Size and length"):
        _, width, height = m.size(b)
        frames = m.length(b)
    cond, lat = m.video(b, prompt, width, height, frames)
    frames, sound = m.sample(b, cond, lat)
    save_video(b, frames, FPS, sound)
