from .._ltx import MODELS, choose_parts, long_video  # noqa: F401 - MODELS: their download links

PARTS = 4

SPEC = {
    "title": "Long video with sound, a prompt per part (LTX-2.5)",
    "purpose": "A video with its sound, longer than one LTX-2.5 clip, from a picture.",
    "description": "The video is made in parts of 8 seconds, each with its own prompt. LTX-2.5 makes the motion and the "
                   "sound together: voices, the place, music. Each part starts from the last frames of the part before, so "
                   "the motion goes on without a cut, and its sound follows the sound so far. Choose the number of parts in "
                   "New task: four parts make about half a minute. Describe what moves, how the camera moves and what is "
                   "heard in each part, and put spoken words in quotes. A face that leaves the frame for long may come back "
                   "a little different; for the same person throughout, use the Wan 2.2 + SVI long video.",
    "tags": ["Video", "Image to Video", "Long video", "LTX-2.5"],
    "choose_parts": choose_parts(PARTS),
    "vram": 32,
}

BEATS = [
    "She turns her head toward the window and smiles, then says softly: \"It is finally snowing.\" The camera slowly pushes in. "
    "Sound: a quiet room, her voice, faint wind outside.",
    "She stands up and walks to the window, resting her hand on the glass. The camera follows her. Sound: her steps on a wooden floor.",
    "She opens the window and laughs as cold air comes in. She says: \"Come and see!\" The camera stays still. Sound: wind, distant traffic.",
    "She turns back toward the room, still smiling, and sits down on the sofa. The camera slowly pulls back. Sound: the room again, quiet music.",
]


def build(b, parts: int = PARTS):
    long_video(b, [BEATS[k] if k < len(BEATS) else "She keeps moving naturally around the room. The camera drifts slowly. Sound: the quiet room."
                   for k in range(parts)])
