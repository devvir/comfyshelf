from .._parts import load_video, model_upscale, save_video

SPEC = {
    "title": "Upscale a video 2×",
    "purpose": "Enlarge a video without changing it.",
    "description": "An upscale model enlarges every frame and sharpens the edges, and the frames are resized to 2×. Nothing "
                   "is drawn again, so the video stays as it is, with its sound and frame rate. A 832×480 video from Wan "
                   "becomes 1664×960. The Upscale Image By node sets the final size.",
    "tags": ["Video", "Upscale"],
    "applies_to": "videos", "menu": "Upscale 2×",  # the Enhance menu of a video
    "vram": 8,
}


def build(b):
    with b.stage("Video"):
        frames, audio, fps = load_video(b)
    with b.stage("Upscale"):
        frames = model_upscale(b, frames, 2)
    save_video(b, frames, fps, audio)
