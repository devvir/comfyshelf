"""HunyuanVideo 1.5 (Tencent): text or a first picture to video at 720p, and its own super-resolution model to
1080p. The settings of ComfyUI's own HunyuanVideo 1.5 templates: 20 steps at CFG 6, shift 7, 121 frames at 24 frames
a second; the 1080p pass enlarges the latent 1.5× with its upscale model and redraws it in 8 distilled steps."""
from __future__ import annotations

from app.graph import Out

from ..templates import Builder

R = "https://huggingface.co/Comfy-Org/HunyuanVideo_1.5_repackaged/resolve/main/split_files"
MODELS = {
    "hunyuanvideo1.5_720p_t2v_fp16.safetensors": ("diffusion_models", f"{R}/diffusion_models/hunyuanvideo1.5_720p_t2v_fp16.safetensors"),
    "hunyuanvideo1.5_720p_i2v_fp16.safetensors": ("diffusion_models", f"{R}/diffusion_models/hunyuanvideo1.5_720p_i2v_fp16.safetensors"),
    "hunyuanvideo1.5_1080p_sr_distilled_fp16.safetensors": ("diffusion_models", f"{R}/diffusion_models/hunyuanvideo1.5_1080p_sr_distilled_fp16.safetensors"),
    "hunyuanvideo15_latent_upsampler_1080p.safetensors": ("latent_upscale_models", f"{R}/latent_upscale_models/hunyuanvideo15_latent_upsampler_1080p.safetensors"),
    "hunyuanvideo15_vae_fp16.safetensors": ("vae", f"{R}/vae/hunyuanvideo15_vae_fp16.safetensors"),
    "qwen_2.5_vl_7b_fp8_scaled.safetensors": ("text_encoders", f"{R}/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors"),
    "byt5_small_glyphxl_fp16.safetensors": ("text_encoders", f"{R}/text_encoders/byt5_small_glyphxl_fp16.safetensors"),
    "sigclip_vision_patch14_384.safetensors": ("clip_vision", "https://huggingface.co/Comfy-Org/sigclip_vision_384/resolve/main/sigclip_vision_patch14_384.safetensors"),
}
FPS = 24
# HunyuanVideo's authors give no negative prompt; it counts here (CFG 6), so a short one for what video models get
# wrong: a still picture, a blur, words and marks over the frame, broken bodies
NEGATIVE = ("static, still image, blurry, low quality, worst quality, overexposed, jpeg artifacts, watermark, text, subtitles, logo, "
            "deformed, distorted, extra fingers, bad anatomy, flickering")


class Hunyuan:
    def __init__(self, b: Builder, kind: str, prompt: str, negative: str = NEGATIVE):
        """kind: t2v or i2v (two models: the picture model has inputs for the first frame)."""
        self.model = b.add("UNETLoader", title="HunyuanVideo 1.5 model", unet_name=f"hunyuanvideo1.5_720p_{kind}_fp16.safetensors", weight_dtype="default")[0]
        clip = b.add("DualCLIPLoader", title="HunyuanVideo 1.5 text encoders", clip_name1="qwen_2.5_vl_7b_fp8_scaled.safetensors",
                     clip_name2="byt5_small_glyphxl_fp16.safetensors", type="hunyuan_video_15", device="default")[0]
        self.vae = b.add("VAELoader", title="HunyuanVideo 1.5 VAE", vae_name="hunyuanvideo15_vae_fp16.safetensors")[0]
        self.vision = None
        with b.stage("Prompt"):
            self.pos = b.text(clip, prompt, "Prompt")
            self.neg = b.text(clip, negative, "Negative prompt")

    def sample(self, b: Builder, latent: Out, pos: Out, neg: Out) -> Out:
        with b.stage("Generate"):
            model = b.add("ModelSamplingSD3", model=self.model, shift=7)[0]
            g = b.add("CFGGuider", title="Guidance", cfg=6, model=model, positive=pos, negative=neg)[0]
            sigmas = b.add("BasicScheduler", title="Steps", scheduler="simple", steps=20, denoise=1, model=self.model)[0]
            noise = b.add("RandomNoise", noise_seed=0)[0]
            how = b.add("KSamplerSelect", sampler_name="euler")[0]
            return b.add("SamplerCustomAdvanced", title="Video", noise=noise, guider=g, sampler=how, sigmas=sigmas, latent_image=latent)[0]

    def text_to_video(self, b: Builder, length: int = 121) -> tuple[Out, Out, Out]:
        """(the video's latent, its width, its height)"""
        with b.stage("Size and length"):
            width, height = b.add("PrimitiveInt", title="Width", value=1280)[0], b.add("PrimitiveInt", title="Height", value=720)[0]
            lat = b.add("EmptyHunyuanVideo15Latent", title="Size and length", width=width, height=height, length=length, batch_size=1)[0]
        return self.sample(b, lat, self.pos, self.neg), width, height

    def image_to_video(self, b: Builder, picture: Out, width: Out, height: Out, length: int = 121) -> Out:
        with b.stage("Size and length"):
            vl = b.add("CLIPVisionLoader", title="Picture encoder", clip_name="sigclip_vision_patch14_384.safetensors")[0]
            self.vision = b.add("CLIPVisionEncode", crop="center", clip_vision=vl, image=picture)[0]
            v = b.add("HunyuanVideo15ImageToVideo", title="Size and length", width=width, height=height, length=length, batch_size=1,
                      positive=self.pos, negative=self.neg, vae=self.vae, start_image=picture, clip_vision_output=self.vision)
        self.picture = picture
        return self.sample(b, v[2], v[0], v[1])

    def to_1080p(self, b: Builder, latent: Out, width: Out, height: Out) -> Out:
        """The video enlarged 1.5× (720p to 1080p) and redrawn by the super-resolution model."""
        with b.stage("1080p"):
            width = b.add("ComfyMathExpression", title="1080p width", expression="a * 3 / 2", **{"values.a": width})[1]
            height = b.add("ComfyMathExpression", title="1080p height", expression="a * 3 / 2", **{"values.a": height})[1]
            up = b.add("LatentUpscaleModelLoader", title="HunyuanVideo 1.5 1080p upscale model", model_name="hunyuanvideo15_latent_upsampler_1080p.safetensors")[0]
            big = b.add("HunyuanVideo15LatentUpscaleWithModel", title="Enlarged 1.5×", upscale_method="bilinear", width=width, height=height,
                        crop="disabled", model=up, samples=latent)[0]
            sr = b.add("UNETLoader", title="HunyuanVideo 1.5 super-resolution model", unet_name="hunyuanvideo1.5_1080p_sr_distilled_fp16.safetensors",
                       weight_dtype="default")[0]
            extra = {"start_image": self.picture, "clip_vision_output": self.vision} if self.vision is not None else {}
            c = b.add("HunyuanVideo15SuperResolution", title="Super-resolution", noise_augmentation=0.7, positive=self.pos, negative=self.neg,
                      latent=big, vae=self.vae, **extra)
            sigmas = b.add("BasicScheduler", title="1080p steps", scheduler="simple", steps=8, denoise=1, model=sr)[0]
            split = b.add("SplitSigmas", step=4, sigmas=sigmas)
            how = b.add("KSamplerSelect", sampler_name="euler")[0]
            shifted = b.add("ModelSamplingSD3", model=sr, shift=2)[0]
            first = b.add("SamplerCustomAdvanced", title="1080p, first steps", noise=b.add("RandomNoise", noise_seed=0)[0],
                          guider=b.add("CFGGuider", cfg=1, model=shifted, positive=c[0], negative=c[1])[0], sampler=how, sigmas=split[0], latent_image=c[2])[0]
            return b.add("SamplerCustomAdvanced", title="1080p, last steps", noise=b.add("DisableNoise")[0],
                         guider=b.add("CFGGuider", cfg=1, model=sr, positive=self.pos, negative=self.neg)[0], sampler=how, sigmas=split[1], latent_image=first)[0]

    def decode(self, b: Builder, latent: Out) -> Out:
        with b.stage("Generate"):
            return b.add("VAEDecodeTiled", samples=latent, vae=self.vae, tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8)[0]
