from .._parts import WAN_NEGATIVE, decode_video, load_video, save_video

SPEC = {
    "title": "Redraw a video (Wan 2.2)",
    "purpose": "Sharper detail in a video, like a hires pass for pictures.",
    "description": "Wan 2.2's low-noise model, the one that draws detail, redraws the video at a low denoise: motion and "
                   "composition stay, detail and sharpness come back. The video keeps its size, its frames, its frame rate "
                   "and its sound. To make it larger too, upscale it first and redraw the larger video. Denoise sets how much "
                   "changes: 0.2 is light, 0.4 redraws more. Describe the video in the prompt. Any length works: the video is "
                   "redrawn in overlapping windows of 81 frames. For faded colours, use Fix colours first.",
    "tags": ["Video", "Upscale", "Wan 2.2"],
    "applies_to": "videos", "menu": "Redraw",  # the Enhance menu of a video
    "vram": 24,
    "tips": {  # what each setting of the window does, shown on its name
        "Prompt": "What the video shows. It starts as the video's latest prompt.",
        "Wan low-noise model": "The Wan 2.2 model that draws the detail.",
        "denoise": "How much of the video changes. 0.2 adds detail lightly, and 0.4 redraws more. Motion and composition stay either way.",
    },
}

PROMPT = "Sharp details, clear focus, natural colours, high quality video."


def build(b):
    clip = b.add("CLIPLoader", title="Wan text encoder", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default")[0]
    vae = b.add("VAELoader", title="Wan VAE", vae_name="wan_2.1_vae.safetensors")[0]
    unet = b.add("UNETLoader", title="Wan low-noise model", unet_name="wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors", weight_dtype="default")[0]
    fast = b.add("LoraLoaderModelOnly", title="4-step LoRA (low noise)", lora_name="wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors",
                 strength_model=1.0, model=unet)[0]
    model = b.add("ModelSamplingSD3", model=fast, shift=5)[0]
    model = b.add("WanContextWindowsManual", title="Windows of 81 frames", model=model, context_length=81, context_overlap=16,
                  context_schedule="standard_uniform", context_stride=1, closed_loop=False, fuse_method="pyramid", freenoise=True,
                  retain_first_frame=False, split_conds_to_windows=False)[0]
    with b.stage("Prompt"):
        pos = b.text(clip, PROMPT, "Prompt")
        neg = b.text(clip, WAN_NEGATIVE, "Negative prompt (not used at CFG 1)")
    with b.stage("Video"):
        frames, audio, fps = load_video(b)
    with b.stage("Size"):
        # Wan draws sizes in steps of 16 and frame counts of 4 × n + 1: the edges and the last frame repeated as
        # needed, never a frame resampled, then cut back off, so the video keeps its size and every frame
        fit = b.add("ShelfVideoFit", title="Fit to Wan", frames=frames, size_step=16, frame_step=4)
        drawn = fit[0]
    with b.stage("Redraw"):
        # in tiles of the picture, never in pieces of time: Wan's VAE encodes two frames at a time from those before
        # them whatever the piece's length, and a second piece starts cold (a flicker every four seconds once redrawn)
        lat = b.add("VAEEncodeTiled", pixels=drawn, vae=vae, tile_size=512, overlap=64, temporal_size=4096, temporal_overlap=8)[0]
        lat = b.add("KSampler", title="Redraw", model=model, positive=pos, negative=neg, latent_image=lat, seed=0, steps=4, cfg=1.0,
                    sampler_name="euler", scheduler="simple", denoise=0.3)[0]
        redrawn = decode_video(b, lat, vae)
    with b.stage("Size"):
        frames = b.add("ShelfVideoCrop", title="The video's own size and frames", frames=redrawn, width=fit[1], height=fit[2], count=fit[3])[0]
    save_video(b, frames, fps, audio)
