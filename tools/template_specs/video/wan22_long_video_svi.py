from .._svi import MODELS, beat, choose_parts, long_video  # noqa: F401 - MODELS: where its files come from

PARTS = 4

SPEC = {
    "title": "Long video, a prompt per part (Wan 2.2 + SVI, 4 steps)",
    "purpose": "A video of any length from a picture, with the same person and clothes from start to end.",
    "description": "The video is made in parts of about five seconds, each with its own prompt. Every part continues the "
                   "motion of the part before and keeps to the first picture, so faces and clothes stay the same even when "
                   "they leave the frame between parts. Stable Video Infinity 2.0 Pro LoRAs on both Wan 2.2 models are made "
                   "for this. Choose the number of parts in New task: four parts make 19 seconds, twelve make about a "
                   "minute. Describe what happens in each part. Each part takes about as long as one Wan 2.2 video.",
    "tags": ["Video", "Image to Video", "Long video", "Wan 2.2"],
    "choose_parts": choose_parts(PARTS),
    "vram": 24,
}


def build(b, parts: int = PARTS):
    long_video(b, [beat(k) for k in range(parts)])
