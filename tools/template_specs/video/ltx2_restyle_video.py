from .._ltx import MODELS  # noqa: F401 - MODELS: their download links
from .._parts import load_image, load_video, save_video

SPEC = {
    "title": "Restyle a video by its outlines, with sound (LTX-2)",
    "purpose": "The motion of a video, drawn again with a new look, and new sound.",
    "description": "The outlines of every frame of your video (Canny edges) guide LTX-2 through its control LoRA, so people and "
                   "things move as in your video. The picture is the new first frame: your video's first frame restyled, by "
                   "an image edit or by hand. Describe the new look and the sound in the prompt. Up to 121 frames of the video "
                   "are used, at about 1280×720 and 24 frames a second, made at half size in 20 steps, then enlarged 2× and "
                   "finished in 3. Low and high threshold set how many outlines are found.",
    "tags": ["Video", "Video to Video", "LTX-2"],
    "vram": 32,
}

PROMPT = ("A squirrel in a garden full of golden ornaments and white flowers, painted in soft watercolour, gentle light. "
          "Sound: birds singing, leaves rustling.")
NEGATIVE = "blurry, low quality, still frame, frames, watermark, overlay, titles, has blurbox, has subtitles"


def build(b):
    ck = b.add("CheckpointLoaderSimple", title="LTX-2 model", ckpt_name="ltx-2-19b-dev-fp8.safetensors")
    control = b.add("LoraLoaderModelOnly", title="Outline control LoRA", lora_name="ltx-2-19b-ic-lora-canny-control.safetensors", strength_model=1, model=ck[0])[0]
    fast = b.add("LoraLoaderModelOnly", title="Distilled LoRA (the finish)", lora_name="ltx-2-19b-distilled-lora-384.safetensors", strength_model=1, model=control)[0]
    clip = b.add("LTXAVTextEncoderLoader", title="LTX-2 text encoder", text_encoder="gemma_3_12B_it_fp4_mixed.safetensors", ckpt_name="ltx-2-19b-dev-fp8.safetensors", device="default")[0]
    audio_vae = b.add("LTXVAudioVAELoader", title="LTX-2 audio VAE", ckpt_name="ltx-2-19b-dev-fp8.safetensors")[0]
    vae = ck[2]
    with b.stage("Prompt"):
        pos, neg = b.text(clip, PROMPT, "Prompt"), b.text(clip, NEGATIVE, "Negative prompt")
    with b.stage("Video and look"):
        frames, _, _ = load_video(b, seconds=18.0)  # 121 frames at most
        look, _ = load_image(b, "New first frame")
    with b.stage("Outlines"):
        frames = b.add("ShelfResizeVideo", title="Video size: the video's shape", frames=frames, scale_by=1.0, megapixels=0.88, size_step=64)[0]
        size = b.add("GetImageSize", title="Video size", image=frames)
        n = b.add("ComfyMathExpression", title="Length (8 × n + 1)", expression="min(121, a - (a - 1) % 8)", **{"values.a": size[2]})[1]
        frames = b.add("ImageFromBatch", title="Frames used", image=frames, batch_index=0, length=n)[0]
        look = b.add("ImageScale", title="New first frame, at the video's size", image=look, upscale_method="lanczos", width=size[0], height=size[1], crop="center")[0]
        half = b.add("ShelfResizeVideo", title="Half size", frames=frames, scale_by=0.5, megapixels=0.0, size_step=1)[0]
        edges = b.add("Canny", title="Outlines", image=half, low_threshold=0.4, high_threshold=0.8)[0]
        small = b.add("GetImageSize", title="Half size", image=edges)
    with b.stage("Generate at half size"):
        cond = b.add("LTXVConditioning", frame_rate=24.0, positive=pos, negative=neg)
        lat = b.add("EmptyLTXVLatentVideo", title="Video at half size", width=small[0], height=small[1], length=small[2], batch_size=1)[0]
        lat = b.add("LTXVImgToVideoInplace", title="New first frame", strength=1, bypass=False, vae=vae, image=look, latent=lat)[0]
        g = b.add("LTXVAddGuide", title="Outlines as guide", frame_idx=0, strength=1, positive=cond[0], negative=cond[1], vae=vae, latent=lat, image=edges)
        snd = b.add("LTXVEmptyLatentAudio", title="Sound", frames_number=small[2], frame_rate=24, batch_size=1, audio_vae=audio_vae)[0]
        av = b.add("LTXVConcatAVLatent", video_latent=g[2], audio_latent=snd)[0]
        steps = b.add("LTXVScheduler", title="Half size: steps", steps=20, max_shift=2.05, base_shift=0.95, stretch=True, terminal=0.1, latent=av)[0]
        out = b.add("SamplerCustomAdvanced", title="Half size", noise=b.add("RandomNoise", noise_seed=0)[0],
                    guider=b.add("CFGGuider", title="Half size: guidance", cfg=3, model=control, positive=g[0], negative=g[1])[0],
                    sampler=b.add("KSamplerSelect", sampler_name="euler")[0], sigmas=steps, latent_image=av)[0]
        parts = b.add("LTXVSeparateAVLatent", av_latent=out)
    with b.stage("Finish at full size"):
        crop = b.add("LTXVCropGuides", positive=g[0], negative=g[1], latent=parts[0])
        up = b.add("LatentUpscaleModelLoader", title="LTX-2 2× upscale model", model_name="ltx-2-spatial-upscaler-x2-1.0.safetensors")[0]
        big = b.add("LTXVLatentUpsampler", title="Enlarged 2×", samples=crop[2], upscale_model=up, vae=vae)[0]
        big = b.add("LTXVImgToVideoInplace", title="New first frame, full size", strength=1, bypass=False, vae=vae, image=look, latent=big)[0]
        av = b.add("LTXVConcatAVLatent", video_latent=big, audio_latent=parts[1])[0]
        out = b.add("SamplerCustomAdvanced", title="Full size", noise=b.add("RandomNoise", noise_seed=0)[0],
                    guider=b.add("CFGGuider", title="Full size: guidance", cfg=1, model=fast, positive=crop[0], negative=crop[1])[0],
                    sampler=b.add("KSamplerSelect", sampler_name="gradient_estimation")[0],
                    sigmas=b.add("ManualSigmas", title="Full size: steps", sigmas="0.909375, 0.725, 0.421875, 0.0")[0], latent_image=av)[1]
        parts = b.add("LTXVSeparateAVLatent", av_latent=out)
        video = b.add("VAEDecodeTiled", samples=parts[0], vae=vae, tile_size=512, overlap=64, temporal_size=4096, temporal_overlap=8)[0]
        sound = b.add("LTXVAudioVAEDecode", samples=parts[1], audio_vae=audio_vae)[0]
    save_video(b, video, 24, sound)
