from .._parts import load_video, save_video, smoother

SPEC = {
    "title": "Smoother motion for a video",
    "purpose": "Twice the frames, for smoother motion.",
    "description": "FILM, a frame interpolation model, draws a new frame between every two frames of the video. The video "
                   "keeps its length and its sound and plays at twice the frame rate, so a 16 frames a second video from "
                   "Wan becomes a smooth 32. Set the multiplier to 3 or 4 for even more frames.",
    "tags": ["Video", "Frame interpolation"],
    "applies_to": "videos", "menu": "Smoother motion",  # the Enhance menu of a video
    "vram": 6,
}


def build(b):
    with b.stage("Video"):
        frames, audio, fps = load_video(b)
    frames = smoother(b, frames)
    with b.stage("Smoother motion"):
        rate = b.add("ComfyMathExpression", title="New frame rate", expression="a * 2", **{"values.a": fps})[0]
    save_video(b, frames, rate, audio)
