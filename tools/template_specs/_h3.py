"""MiniMax H3: video and its stereo sound made together, from text, a first picture, a first and a last picture, or
reference pictures of the characters. The settings of ComfyUI's own H3 templates: res_multistep at 20 steps with no
CFG, about 0.4 megapixels, lengths on H3's grid of 17 × n + 5 frames at 24 frames a second. FastH3 is an 8-step
version, Pika H3 Flex a LoRA for first frame to last frame in 6 steps, and LightX2V's Turbo a LoRA for the reference
model in 8 steps (made with a shift of 6 for the picture and 3 for the sound)."""
from __future__ import annotations

from app.graph import Out

from ..templates import Builder

H = "https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/main"
MODELS = {
    "minimax_h3_fl2va_pruned_int8_convrot.safetensors": ("diffusion_models", f"{H}/diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors"),
    "minimax_h3_ref2va_pruned_int8_convrot.safetensors": ("diffusion_models", f"{H}/diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors"),
    "fastvideo_fasth3_8step_v2_pruned_int8_convrot.safetensors": (
        "diffusion_models", "https://huggingface.co/FastVideo/FastVideo-FastH3-Comfy/resolve/main/diffusion_models/fastvideo_fasth3_8step_v2_pruned_int8_convrot.safetensors"),
    "minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors": (
        "loras", "https://huggingface.co/lightx2v/Minimax-h3-Turbo/resolve/main/minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors"),
    "pika_h3_flex_fl2va_v1_bf16.safetensors": ("loras", f"{H}/loras/pika_h3_flex_fl2va_v1_bf16.safetensors"),
    "minimax_h3_video_vae_int8_convrot.safetensors": ("vae", f"{H}/vae/minimax_h3_video_vae_int8_convrot.safetensors"),
    "minimax_h3_audio_vae_fp32.safetensors": ("vae", f"{H}/vae/minimax_h3_audio_vae_fp32.safetensors"),
    "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors": ("text_encoders", f"{H}/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"),
}
FPS = 24
LENGTH = "max(5, round(a * 24)) + (5 - (max(5, round(a * 24)) % 17)) % 17"  # seconds to frames on H3's grid


class H3:
    def __init__(self, b: Builder, model: str = "minimax_h3_fl2va_pruned_int8_convrot.safetensors", title: str = "MiniMax H3 model"):
        self.model = b.add("UNETLoader", title=title, unet_name=model, weight_dtype="default")[0]
        self.clip = b.add("CLIPLoader", title="MiniMax H3 text encoder", clip_name="qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", type="minimax", device="default")[0]
        self.vae = b.add("VAELoader", title="MiniMax H3 video VAE", vae_name="minimax_h3_video_vae_int8_convrot.safetensors")[0]
        self.audio_vae = b.add("VAELoader", title="MiniMax H3 audio VAE", vae_name="minimax_h3_audio_vae_fp32.safetensors")[0]

    @staticmethod
    def prompt(b: Builder, text: str) -> Out:
        with b.stage("Prompt"):
            return b.add("PrimitiveStringMultiline", title="Prompt", value=text)[0]

    @staticmethod
    def length(b: Builder, seconds: float = 5) -> Out:
        s = b.add("PrimitiveFloat", title="Seconds", value=seconds)[0]
        return b.add("ComfyMathExpression", title="Frames", expression=LENGTH, **{"values.a": s})[1]

    @staticmethod
    def size(b: Builder, picture: Out | None = None, width: int = 864, height: int = 480) -> tuple[Out | None, Out, Out]:
        """A fixed size (shown as Width and Height), or the picture's shape at about 0.4 megapixels, sides a multiple of 32."""
        if picture is None:
            return None, b.add("PrimitiveInt", title="Width", value=width)[0], b.add("PrimitiveInt", title="Height", value=height)[0]
        img = b.add("ImageScaleToTotalPixels", title="Video size: the picture's shape", image=picture, upscale_method="lanczos",
                    megapixels=0.4, resolution_steps=32)[0]
        s = b.add("GetImageSize", title="Video size", image=img)
        return img, s[0], s[1]

    def video(self, b: Builder, prompt: Out, width: Out, height: Out, frames: Out, first: Out | None = None, last: Out | None = None) -> tuple[Out, Out]:
        with b.stage("Size and length"):
            extra = {k: v for k, v in (("first_frame", first), ("last_frame", last)) if v is not None}
            v = b.add("MiniMaxH3ImageToVideo", title="Size and length", prompt=prompt, width=width, height=height, length=frames,
                      clip=self.clip, vae=self.vae, **extra)
        return v[0], v[1]

    def references(self, b: Builder, prompt: Out, width: Out, height: Out, frames: Out, pictures: list[Out]) -> tuple[Out, Out]:
        with b.stage("Size and length"):
            refs = {f"ref_images.ref_image_{i}": p for i, p in enumerate(pictures)}
            v = b.add("MiniMaxH3ReferenceToVideo", title="Size and length", prompt=prompt, width=width, height=height, length=frames,
                      ref_image_size="match", clip=self.clip, vae=self.vae, audio_vae=self.audio_vae, **refs)
        return v[0], v[1]

    def sample(self, b: Builder, cond: Out, latent: Out, steps: int = 20, sampler: str = "res_multistep", sigmas: str = "",
               model: Out | None = None) -> tuple[Out, Out]:
        """(frames, sound)"""
        with b.stage("Generate"):
            model = model or self.model
            g = b.add("BasicGuider", title="Guidance", model=model, conditioning=cond)[0]
            if sigmas:
                s = b.add("ManualSigmas", title="Steps", sigmas=sigmas)[0]
            else:
                s = b.add("BasicScheduler", title="Steps", scheduler="simple", steps=steps, denoise=1, model=model)[0]
            out = b.add("SamplerCustomAdvanced", title="Video", noise=b.add("RandomNoise", noise_seed=0)[0], guider=g,
                        sampler=b.add("KSamplerSelect", sampler_name=sampler)[0], sigmas=s, latent_image=latent)[0]
            return b.add("VAEDecode", samples=out, vae=self.vae)[0], b.add("VAEDecodeAudio", title="Sound", samples=out, vae=self.audio_vae)[0]
