from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from .._parts import save_video

SPEC = {
    "title": 'Text to video with sound (FastH3, 8 steps)',
    "purpose": 'A video and its stereo sound, from words, fast.',
    "description": 'FastH3 is MiniMax H3 distilled to 8 steps, a few times faster than the 20-step model, with the same kind of prompt: the scene, what happens in order, the camera and the audio. The video is 864×480 at 24 frames a second. Seconds sets the length.',
    "tags": ["Video", 'Text to Video', "MiniMax H3"],
    "vram": 32,
}


def build(b):
    m = H3(b, "fastvideo_fasth3_8step_v2_pruned_int8_convrot.safetensors", "FastH3 model")
    model = b.add("MiniMaxH3SigmaShift", title="FastH3 shift", shift_video=10, shift_audio=3, model=m.model)[0]
    prompt = m.prompt(b, 'A street musician plays a trumpet on a rainy night street in a big city, neon signs reflecting in the puddles. People with umbrellas pass by; one stops to listen. The camera slowly circles him. Audio: the trumpet melody, rain, distant traffic.')
    with b.stage("Size and length"):
        _, width, height = m.size(b)
        frames = m.length(b)
    cond, lat = m.video(b, prompt, width, height, frames)
    frames, sound = m.sample(b, cond, lat, steps=8, model=model)
    save_video(b, frames, FPS, sound)
