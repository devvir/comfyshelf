from .._parts import load_video, save_video

SPEC = {
    "title": "Fix a video's colours",
    "purpose": "Colours brought back to those of the first frame.",
    "description": "Videos from fast models often fade as they go on: colours wash out, contrast drops, the tint drifts. "
                   "Every frame is matched to the colours of the video's first frame, which for image to video is your "
                   "picture. Strength sets how far: 1 matches fully, 0.5 halfway. The method mkl_lab keeps natural colours; "
                   "histogram matches harder.",
    "tags": ["Video", "Colour"],
    "applies_to": "videos", "menu": "Fix colours",  # the Enhance menu of a video
    "vram": 2,
}


def build(b):
    with b.stage("Video"):
        frames, audio, fps = load_video(b)
    with b.stage("Colours"):
        first = b.add("ImageFromBatch", title="Colours from the first frame", image=frames, batch_index=0, length=1)[0]
        frames = b.add("ColorTransfer", title="Colours matched", image_target=frames, image_ref=first, method="mkl_lab",
                       source_stats="per_frame", strength=1.0)[0]
    save_video(b, frames, fps, audio)
