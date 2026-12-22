from .._parts import WAN_NEGATIVE, decode_video, load_video, save_video

SPEC = {
    "title": "Redraw a video (Wan 2.2)",
    "purpose": "Sharper detail in a video, like a hires pass for pictures.",
    "description": "The video is resized to about 1280×720 (megapixels: 0.88; 0.38 keeps Wan's 832×480), then Wan 2.2's "
                   "low-noise model, the one that draws detail, redraws it at a low denoise: motion and composition stay, "
                   "detail and sharpness come back. Denoise sets how much changes: 0.2 is light, 0.4 redraws more. Describe "
                   "the video in the prompt. Any length works: the video is redrawn in overlapping windows of 81 frames. The "
                   "sound and frame rate are kept. For faded colours, use Fix colours first.",
    "tags": ["Video", "Upscale", "Wan 2.2"],
    "applies_to": "videos", "menu": "Redraw",  # the Enhance menu of a video
    "vram": 24,
    "tips": {  # what each setting of the window does, shown on its name
        "Prompt": "What the video shows. It starts as the video's latest prompt.",
        "Wan low-noise model": "The Wan 2.2 model that draws the detail.",
        "megapixels": "The size the video is redrawn at. 0.88 is about 1280×720, and 0.38 keeps Wan's 832×480. Larger is sharper but slower.",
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
        frames = b.add("ImageScaleToTotalPixels", title="Size to redraw at", image=frames, upscale_method="lanczos", megapixels=0.88,
                       resolution_steps=16)[0]
        n = b.add("GetImageSize", title="Frames in the video", image=frames)[2]
        keep = b.add("ComfyMathExpression", title="Frames Wan can take (4 × n + 1)", expression="a - (a - 1) % 4", **{"values.a": n})[1]
        frames = b.add("ImageFromBatch", image=frames, batch_index=0, length=keep)[0]
    with b.stage("Redraw"):
        lat = b.add("VAEEncodeTiled", pixels=frames, vae=vae, tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8)[0]
        lat = b.add("KSampler", title="Redraw", model=model, positive=pos, negative=neg, latent_image=lat, seed=0, steps=4, cfg=1.0,
                    sampler_name="euler", scheduler="simple", denoise=0.3)[0]
        frames = decode_video(b, lat, vae)
    save_video(b, frames, fps, audio)
