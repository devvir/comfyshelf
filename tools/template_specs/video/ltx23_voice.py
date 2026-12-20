from .._ltx import LTX, MODELS, picture_size  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video

SPEC = {
    "title": "Image to video in a voice you give (LTX-2.3)",
    "purpose": "A picture that speaks your words in a chosen voice.",
    "description": "The picture is the first frame. Write what the person says in quotes, and give a recording of the voice "
                   "to use: a few seconds of someone speaking clearly. LTX-2.3's identity LoRA makes the person speak the words "
                   "in that voice, with the lips following. The video takes the picture's shape at about 1280×720 and 24 frames "
                   "a second. Seconds sets the length.",
    "tags": ["Video", "Image to Video", "Audio", "LTX-2.3"],
    "vram": 32,
}

PROMPT = ("An old man in a library looks up from his book and says warmly: \"Every story begins with a single question.\" "
          "He smiles. The camera holds a close-up. Sound: his voice, a quiet room.")


def build(b):
    m = LTX(b, "2.3", PROMPT, lora=("ltx-2.3-id-lora-talkvid-3k.safetensors", 1.0))
    with b.stage("Picture and voice"):
        img, _ = load_image(b, "First frame")
        img, width, height = picture_size(b, img)
        voice = b.add("LoadAudio", title="Voice to use", audio="example.mp3")[0]
    with b.stage("Prompt"):
        r = b.add("LTXVReferenceAudio", title="The voice", identity_guidance_scale=3, start_percent=0, end_percent=1, model=m.model,
                  positive=m.pos, negative=m.neg, reference_audio=voice, audio_vae=m.audio_vae)
    frames, sound, fps = m.video(b, width, height, seconds=8, picture=img, pos=r[1], neg=r[2], model=r[0])
    save_video(b, frames, fps, sound)
