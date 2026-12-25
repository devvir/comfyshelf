from .._parts import decode_video, save_video
from .._wan_more import MODELS, Base  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "Text to video (Wan 2.1)",
    "purpose": "A 5-second video from words, with a Wan 2.1 model.",
    "description": "One model makes the whole video, so this is the template for a Wan 2.1 model of your own, such as a finetune: "
                   "81 frames at 832×480, 5 seconds at 16 frames a second, in 20 steps. A model made for few steps needs fewer, and a "
                   "CFG of 1. Wan 2.2 moves better, and has a template of its own.",
    "tags": ["Video", "Text to Video", "Wan 2.1"],
    "vram": 24,
}


def build(b):
    w = Base(b, "A fox runs through fresh snow at the edge of a forest, kicking up powder. The camera follows from the side.")
    unet = b.add("UNETLoader", title="Wan 2.1 model", unet_name="wan2.1_t2v_14B_fp8_scaled.safetensors", weight_dtype="default")[0]
    model = b.add("ModelSamplingSD3", model=unet, shift=8)[0]
    with b.stage("Generate"):
        size = b.add("EmptyHunyuanLatentVideo", title="Size and length", width=832, height=480, length=81, batch_size=1)[0]
        lat = b.add("KSampler", title="Video", model=model, positive=w.pos, negative=w.neg, latent_image=size, seed=0, steps=20, cfg=6,
                    sampler_name="uni_pc", scheduler="simple", denoise=1)[0]
        frames = decode_video(b, lat, w.vae)
    save_video(b, frames, 16)
