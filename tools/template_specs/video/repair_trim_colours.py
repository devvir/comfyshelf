"""TEMPORARY: remove with engine/comfyshelf_repair once the videos it is for are repaired."""
from .._parts import load_video, save_video

SPEC = {
    "title": "Repair colours after a trim (temporary)",
    "purpose": "Removes the magenta-red cast of a video trimmed before 20 December 2026.",
    "description": "Videos trimmed by ComfyShelf before 20 December 2026 were saved without saying how to read their "
                   "colours, so they were read with the wrong conversion and took a magenta-red cast. A video extended "
                   "from one took the cast into all its frames. Every frame is converted back. Only for those videos: on "
                   "any other video, this adds the opposite cast. Strength 1 undoes the cast fully.",
    "tags": ["Video", "Colour"],
    "applies_to": "videos", "menu": "Repair trim colours",  # the Enhance menu of a video
    "vram": 2,
    "tips": {  # what each setting of the window does, shown on its name
        "Strength": "How much of the magenta-red cast is undone. 1 undoes it fully.",
    },
}


def build(b):
    with b.stage("Video"):
        frames, audio, fps = load_video(b)
    with b.stage("Colours"):
        strength = b.add("PrimitiveFloat", title="Strength", value=1.0)[0]
        frames = b.add("ShelfRepairTrimColours", title="Colours read as they were made", images=frames, strength=strength)[0]
    save_video(b, frames, fps, audio)
