from .._parts import story_video

SPEC = {
    "title": "A story in 10 parts, from your words (Wan 2.2, 4 steps)",
    "purpose": "Tell a 50-second story in your own language. It is split into 10 parts, each with its own prompt.",
    "description": "Write the whole story in any language. The prompt helper splits it into 10 parts of about five seconds "
                   "each, with about the same amount of action in each, then writes a Wan 2.2 prompt for every part. The video "
                   "starts from the first picture and is made one part at a time, each part from the last frame of the part "
                   "before. The parts are joined into one video of 801 frames, 50 seconds at 16 frames a second. "
                   "The split and every prompt show on the canvas. Each part's colours are matched to the first picture's, so "
                   "they do not drift; when the story moves to other light, lower colour strength. Detail can still drift "
                   "a little over many parts.",
    "tags": ["Video", "Image to Video", "Prompt helper", "Wan 2.2"],
    "vram": 24,
}


def build(b):
    story_video(b, 10)
