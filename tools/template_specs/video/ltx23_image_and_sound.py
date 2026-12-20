from .._ltx import LTX, MODELS, picture_size  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

SPEC = {
    "title": "Image and sound to video (LTX-2.3)",
    "purpose": "A picture brought to life on a sound you give: a voice, a song.",
    "description": "The picture is the first frame and the sound you give is kept as it is. LTX-2.3 makes the motion to fit it: "
                   "lips that follow the words, a body that moves with the music. Describe who speaks or sings and how the camera "
                   "moves. The video takes the picture's shape at about 1280×720 and 24 frames a second. Seconds sets the length, "
                   "and the sound is cut to it.",
    "tags": ["Video", "Image to Video", "Audio", "LTX-2.3"],
    "vram": 32,
}

PROMPT = ("A man in a desert speaks straight to the camera with calm confidence, his hands moving as he talks. The wind moves his "
          "shirt. The camera holds a medium close-up.")


def build(b):
    m = LTX(b, "2.3", PROMPT)
    with b.stage("Picture and sound"):
        img, _ = load_image(b, "First frame")
        img, width, height = picture_size(b, img)
        audio = b.add("LoadAudio", title="Sound", audio="example.mp3")[0]
    frames, sound, fps = m.video(b, width, height, seconds=8, picture=img, audio=audio)
    save_video(b, frames, fps, sound)
