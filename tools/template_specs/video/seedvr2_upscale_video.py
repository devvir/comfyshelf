from .._parts import load_video, save_video

SPEC = {
    "title": "Upscale a video 2×, with detail (SeedVR2)",
    "purpose": "A larger, sharper video with the same action.",
    "description": "SeedVR2, a model made to restore video, draws the fine detail of a larger version in one step. It reads the frames "
                   "together, so the detail holds still from frame to frame, and it follows the video closely: the people, the "
                   "motion, the length and the sound stay. An 832×480 video becomes 1664×960. It takes much longer than Upscale 2×, "
                   "which only sharpens edges. For a video whose picture is soft or blocky, not for one with wrong shapes: "
                   "a hand with six fingers stays one.",
    "tags": ["Video", "Upscale"],
    "applies_to": "videos", "menu": "Upscale 2×, more detail",  # the Enhance menu of a video
    # every frame of the larger video is held in the machine's memory several times at once: a long video is given a
    # piece at a time, each a job of its own, and the pieces are joined (app/segments.py). A few frames more are read
    # at each end of a piece than are kept, so the detail does not jump where two pieces meet
    "segments": {"frames": 120, "overlap": 8},
    "vram": 16,
    "tips": {  # what each setting of the window does, shown on its name
        "SeedVR2 model": "The model that draws the detail. The 3B models are the fastest. The 7B ones draw more detail and take about twice as long.",
        "Times larger": "Times the video's size. 2 suits a video of 480 lines on a desktop screen. A larger size takes longer and more memory.",
    },
}
HF = "https://huggingface.co/Comfy-Org/SeedVR2/resolve/main"
MODELS = {
    "seedvr2_3b_fp16.safetensors": ("diffusion_models", f"{HF}/diffusion_models/seedvr2_3b_fp16.safetensors"),
    "seedvr2_ema_vae_fp16.safetensors": ("vae", f"{HF}/vae/seedvr2_ema_vae_fp16.safetensors"),
}


def build(b):
    model = b.add("UNETLoader", title="SeedVR2 model", unet_name="seedvr2_3b_fp16.safetensors", weight_dtype="default")[0]
    vae = b.add("VAELoader", title="SeedVR2 VAE", vae_name="seedvr2_ema_vae_fp16.safetensors")[0]
    with b.stage("Video"):
        frames, audio, fps = load_video(b)
    with b.stage("Size"):
        times = b.add("PrimitiveFloat", title="Times larger", value=2.0)[0]
        large = b.add("ShelfResizeVideo", title="The larger size", frames=frames, scale_by=times, megapixels=0.0, size_step=2)[0]
        padded = b.add("SeedVR2Preprocess", title="Fit to SeedVR2", resized_images=large)[0]
    with b.stage("Detail"):
        lat = b.add("VAEEncode", pixels=padded, vae=vae)[0]
        # as many frames at a time as the card has room for, the pieces sharing a few frames and faded into each other
        cut = b.add("SeedVR2TemporalChunk", title="In pieces that fit the card", latent=lat, temporal_overlap=2, chunking_mode="auto")
        cond = b.add("SeedVR2Conditioning", model=model, vae_conditioning=cut[0])
        drawn = b.add("KSampler", title="Draw the detail", model=model, positive=cond[0], negative=cond[1], latent_image=cut[0], seed=0, steps=1, cfg=1.0,
                      sampler_name="euler", scheduler="simple", denoise=1.0)[0]
        whole = b.add("SeedVR2TemporalMerge", title="The pieces joined", latents=drawn, temporal_overlap=cut[1])[0]
        frames = b.add("VAEDecode", samples=whole, vae=vae)[0]
    with b.stage("Size"):
        frames = b.add("SeedVR2PostProcessing", title="The video's own frames and colours", images=frames, original_resized_images=large,
                       color_correction_method="lab")[0]
    save_video(b, frames, fps, audio)
