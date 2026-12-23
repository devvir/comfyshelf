from .._parts import UPSCALER, load_video, save_video

SPEC = {
    "title": "Upscale a video 2×",
    "purpose": "Enlarge a video without changing it.",
    "description": "An upscale model enlarges every frame and sharpens the edges, and the frames are resized to 2×. Nothing "
                   "is drawn again, so the video stays as it is, with its sound and frame rate. A 832×480 video from Wan "
                   "becomes 1664×960. The upscale node's scale by sets the final size. The frames are upscaled a few at a "
                   "time on the card, so a long video needs no more memory than its result.",
    "tags": ["Video", "Upscale"],
    "applies_to": "videos", "menu": "Upscale 2×",  # the Enhance menu of a video
    "vram": 8,
}


def build(b):
    with b.stage("Video"):
        frames, audio, fps = load_video(b)
    with b.stage("Upscale"):
        m = b.add("UpscaleModelLoader", title="Upscale model", model_name=UPSCALER)[0]
        frames = b.add("ShelfUpscaleVideo", title="Upscale, a few frames at a time on the card", upscale_model=m, frames=frames, scale_by=2.0)[0]
    save_video(b, frames, fps, audio)
