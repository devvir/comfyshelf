from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

SPEC = {
    "title": 'First frame to last frame with sound (Pika H3 Flex)',
    "purpose": 'A video that goes from one picture to another, with its sound.',
    "description": "Give the first and the last frame and describe the path between them. Pika's Flex LoRA on MiniMax H3 pins both pictures and makes the motion and the sound in 6 steps. The video takes the first picture's shape at about 0.4 megapixels and 24 frames a second. Seconds sets the length.",
    "tags": ["Video", 'Image to Video', "MiniMax H3"],
    "vram": 32,
    "applies_to": "images", "menu": "First to last frame (MiniMax H3)",  # Convert to video, with two pictures picked
    "together": {"min": 2, "max": 2, "names": ["First frame", "Last frame"]},
    "tips": {
        "Prompt": "What happens between the two pictures, and how the camera moves.",
        "megapixels": "The size of the video, in millions of pixels. It takes the first picture's shape. A larger video takes much longer.",
        "MiniMax H3 model": "The model that makes the motion and the sound.",
        "Seconds": "The length of the video. H3 was made for 5 to 15 seconds.",
    },
}


def build(b):
    m = H3(b)
    model = b.add("LoraLoaderModelOnly", title="Pika H3 Flex LoRA", lora_name="pika_h3_flex_fl2va_v1_bf16.safetensors", strength_model=1, model=m.model)[0]
    prompt = m.prompt(b, 'The person turns around in one smooth motion, ending in the pose of the last frame. Audio: a whoosh, soft music.')
    with b.stage("Pictures"):
        first, _ = load_image(b, "First frame")
        last, _ = load_image(b, "Last frame")
    with b.stage("Size and length"):
        first, width, height = m.size(b, first)
        last = b.add("ImageScale", title="Last frame, at the video's size", image=last, upscale_method="lanczos", width=width, height=height, crop="center")[0]
        frames = m.length(b)
    cond, lat = m.video(b, prompt, width, height, frames, first=first, last=last)
    frames, sound = m.sample(b, cond, lat, sampler="lcm", sigmas="1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0", model=model)
    save_video(b, frames, FPS, sound)
