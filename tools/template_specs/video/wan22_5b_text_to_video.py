from .._parts import WAN_NEGATIVE, save_video

SPEC = {
    "title": "Wan 2.2 5B: text to video, 720p",
    "purpose": "A sharper 5-second video on less memory.",
    "description": "Wan 2.2's small 5B model makes 121 frames at 1280×704, 24 frames a second, in 20 steps. It needs far "
                   "less memory than the 14B models and gives a higher resolution, with simpler motion. To start from a "
                   "picture instead, add a Load Image node and wire it to the start image input of the latent node.",
    "tags": ["Video", "Text to Video", "Wan 2.2"],
    "vram": 14,
}


def build(b):
    unet = b.add("UNETLoader", title="Wan 5B model", unet_name="wan2.2_ti2v_5B_fp16.safetensors", weight_dtype="default")
    clip = b.add("CLIPLoader", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default")
    vae = b.add("VAELoader", vae_name="wan2.2_vae.safetensors")
    model = b.add("ModelSamplingSD3", model=unet[0], shift=8)
    with b.stage("Prompt"):
        pos = b.text(clip[0], "Waves roll onto a black sand beach at dusk; foam spreads and slides back. A slow aerial shot moving along the shore.", "Prompt")
        neg = b.text(clip[0], WAN_NEGATIVE, "Negative prompt")
    with b.stage("Generate"):
        lat = b.add("Wan22ImageToVideoLatent", title="Size and length", vae=vae[0], width=1280, height=704, length=121, batch_size=1)
        s = b.add("KSampler", model=model[0], positive=pos, negative=neg, latent_image=lat[0], seed=0, steps=20, cfg=5.0,
                  sampler_name="uni_pc", scheduler="simple", denoise=1.0)
        frames = b.add("VAEDecode", samples=s[0], vae=vae[0])[0]
    save_video(b, frames, 24)
