from .._parts import decode_video, load_image, save_video, video_size
from .._wan_more import MODELS, Base  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "Image to video (Wan 2.1)",
    "purpose": "Bring a picture to life with a Wan 2.1 model.",
    "description": "The picture is the first frame, and the prompt says what happens. One model makes the whole video, so this is "
                   "the template for a Wan 2.1 model of your own, such as a finetune: 81 frames, 5 seconds at 16 frames a second, "
                   "in 20 steps. A model made for few steps needs fewer, and a CFG of 1. Wan 2.2 moves better, and has a template of its own.",
    "tags": ["Video", "Image to Video", "Wan 2.1"],
    "vram": 24,
}


def build(b):
    w = Base(b, "The woman turns her head and smiles as the wind moves her hair. The camera slowly pushes in.")
    unet = b.add("UNETLoader", title="Wan 2.1 model", unet_name="wan2.1_i2v_480p_14B_fp8_scaled.safetensors", weight_dtype="default")[0]
    model = b.add("ModelSamplingSD3", model=unet, shift=8)[0]
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
        img, width, height = video_size(b, img)
    with b.stage("Generate"):
        v = b.add("WanImageToVideo", title="Size and length", width=width, height=height, length=81, batch_size=1, positive=w.pos, negative=w.neg,
                  vae=w.vae, start_image=img, clip_vision_output=w.vision(b, img))
        lat = b.add("KSampler", title="Video", model=model, positive=v[0], negative=v[1], latent_image=v[2], seed=0, steps=20, cfg=6,
                    sampler_name="uni_pc", scheduler="simple", denoise=1)[0]
        frames = decode_video(b, lat, w.vae)
    save_video(b, frames, 16)
