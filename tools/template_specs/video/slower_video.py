from .._parts import load_video, save_video, smoother

SPEC = {
    "title": "Slower video",
    "purpose": "Slow motion without stutter: up to four times slower.",
    "description": "FILM, a frame interpolation model, draws three new frames between every two frames of the video, "
                   "and the video plays them at a lower rate. Set How much slower: 2 makes a 5 second clip last 10 "
                   "seconds, still smooth. Up to about 2 looks natural; fast or tangled motion, like hands, turns soft "
                   "beyond that. The new video has no sound, since slowed sound is no use.",
    "tags": ["Video", "Frame interpolation", "Slow motion"],
    "applies_to": "videos", "menu": "Slower",  # the Enhance menu of a video
    "vram": 6,
    "tips": {  # what each setting of the window does, shown on its name
        "How much slower": "2 makes a 5 second clip last 10 seconds. Up to about 2 looks natural. Beyond that, fast motion such as hands turns soft.",
    },
}


def build(b):
    with b.stage("Video"):
        frames, _audio, fps = load_video(b)
    frames = smoother(b, frames, 4)
    with b.stage("Slower"):
        slower = b.add("PrimitiveFloat", title="How much slower", value=2.0)[0]
        rate = b.add("ComfyMathExpression", title="New frame rate", expression="a * 4 / b", **{"values.a": fps, "values.b": slower})[0]
    save_video(b, frames, rate)
