from .._parts import Wan, helper_model, save_video, write, your_words

SPEC = {
    "title": "From your words, in any language (Wan 2.2, 4 steps)",
    "purpose": "Describe a short clip in your own language. The video prompt is written for you.",
    "description": "Write what should happen in any language. The prompt helper writes the English prompt Wan 2.2 reads "
                   "best: the scene, then the motion in the order it happens, then the camera. Wan 2.2's 14B model then "
                   "makes 81 frames at 832×480, played at 16 frames a second, in 4 steps. The written prompt shows on "
                   "the canvas.",
    "tags": ["Video", "Text to Video", "Prompt helper", "Wan 2.2"],
    "vram": 24,
}


def build(b):
    words = your_words(b, "un zorro rojo trotando por la nieve en un bosque de pinos; la cámara lo sigue a su altura")
    llm = helper_model(b)
    prompt = write(b, llm, words, "video", "Video prompt")
    w = Wan(b, "t2v", prompt)
    with b.stage("Generate"):
        lat = b.add("EmptyHunyuanLatentVideo", title="Size and length", width=832, height=480, length=81, batch_size=1)
        frames = w.sample(b, w.pos, w.neg, lat[0])
    save_video(b, frames, 16)
