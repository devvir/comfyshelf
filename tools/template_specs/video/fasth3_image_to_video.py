from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

SPEC = {
    "title": 'Image to video with sound (FastH3, 8 steps)',
    "purpose": 'Bring a still picture to life, with its sound, fast.',
    "description": "The picture is the first frame. FastH3 is MiniMax H3 distilled to 8 steps, a few times faster than the 20-step model, with the same kind of prompt: the scene, what happens in order, the camera and the audio. The video takes the picture's shape at about 0.4 megapixels at 24 frames a second. Seconds sets the length.",
    "tags": ["Video", 'Image to Video', "MiniMax H3"],
    "vram": 32,
}


def build(b):
    m = H3(b, "fastvideo_fasth3_8step_v2_pruned_int8_convrot.safetensors", "FastH3 model")
    model = b.add("MiniMaxH3SigmaShift", title="FastH3 shift", shift_video=10, shift_audio=3, model=m.model)[0]
    prompt = m.prompt(b, 'The person in the picture looks up, smiles and waves at someone off screen. The camera pushes in slowly. Audio: a busy cafe, cheerful chatter.')
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
    with b.stage("Size and length"):
        img, width, height = m.size(b, img)
        frames = m.length(b)
    cond, lat = m.video(b, prompt, width, height, frames, first=img)
    frames, sound = m.sample(b, cond, lat, steps=8, model=model)
    save_video(b, frames, FPS, sound)
