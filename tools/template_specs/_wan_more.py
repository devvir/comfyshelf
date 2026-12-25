"""Wan's specialised models: camera moves and control from a video (Wan 2.2 Fun), speech to video (Wan 2.2 S2V), a
picture moved by a video (Wan Animate 2), and Wan 2.1's own models, VACE, WanMove and InfiniteTalk. The settings of ComfyUI's
own templates for each."""
from __future__ import annotations

from app.graph import Out

from ..templates import Builder
from ._parts import WAN_NEGATIVE_ZH

R21 = "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files"
R22 = "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files"
KJ = "https://huggingface.co/Kijai"
MODELS = {
    **{f"wan2.2_fun_{k}_{n}_noise_14B_fp8_scaled.safetensors": ("diffusion_models", f"{R22}/diffusion_models/wan2.2_fun_{k}_{n}_noise_14B_fp8_scaled.safetensors")
       for k in ("camera", "control") for n in ("high", "low")},
    "wan2.2_s2v_14B_fp8_scaled.safetensors": ("diffusion_models", f"{R22}/diffusion_models/wan2.2_s2v_14B_fp8_scaled.safetensors"),
    "wav2vec2_large_english_fp16.safetensors": ("audio_encoders", f"{R22}/audio_encoders/wav2vec2_large_english_fp16.safetensors"),
    "wan_animate_2_distill_int8_convrot.safetensors": (
        "diffusion_models", "https://huggingface.co/Comfy-Org/Wan-Animate-2/resolve/main/diffusion_models/wan_animate_2_distill_int8_convrot.safetensors"),
    "Wan2_1_VAE_bf16.safetensors": ("vae", f"{KJ}/WanVideo_comfy/resolve/main/Wan2_1_VAE_bf16.safetensors"),
    "wan2.1_i2v_480p_14B_fp8_scaled.safetensors": ("diffusion_models", f"{R21}/diffusion_models/wan2.1_i2v_480p_14B_fp8_scaled.safetensors"),
    "wan2.1_t2v_14B_fp8_scaled.safetensors": ("diffusion_models", f"{R21}/diffusion_models/wan2.1_t2v_14B_fp8_scaled.safetensors"),
    "wan2.1_vace_14B_fp16.safetensors": ("diffusion_models", f"{R21}/diffusion_models/wan2.1_vace_14B_fp16.safetensors"),
    "Wan21_CausVid_14B_T2V_lora_rank32.safetensors": ("loras", f"{KJ}/WanVideo_comfy/resolve/main/Wan21_CausVid_14B_T2V_lora_rank32.safetensors"),
    "Wan21-WanMove_fp8_scaled_e4m3fn_KJ.safetensors": ("diffusion_models", f"{KJ}/WanVideo_comfy_fp8_scaled/resolve/main/WanMove/Wan21-WanMove_fp8_scaled_e4m3fn_KJ.safetensors"),
    "Wan2_1-I2V-14B-480p_fp8_e4m3fn_scaled_KJ.safetensors": (
        "diffusion_models", f"{KJ}/WanVideo_comfy_fp8_scaled/resolve/main/I2V/Wan2_1-I2V-14B-480p_fp8_e4m3fn_scaled_KJ.safetensors"),
    "wan2.1_infiniteTalk_multi_fp16.safetensors": ("model_patches", f"{R21}/model_patches/wan2.1_infiniteTalk_multi_fp16.safetensors"),
    "wav2vec2-chinese-base_fp16.safetensors": ("audio_encoders", f"{KJ}/wav2vec2_safetensors/resolve/main/wav2vec2-chinese-base_fp16.safetensors"),
}


class Base:
    """Wan's text encoder and VAE, and the prompt and negative prompt (the authors' own, in Chinese: used here, as the
    specialised models run with CFG or were tuned with it)."""

    def __init__(self, b: Builder, prompt: str, vae: str = "wan_2.1_vae.safetensors", negative: str = WAN_NEGATIVE_ZH, title: str = "Prompt"):
        self.clip = b.add("CLIPLoader", title="Wan text encoder", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default")[0]
        self.vae = b.add("VAELoader", title="Wan VAE", vae_name=vae)[0]
        with b.stage("Prompt"):
            self.pos = b.text(self.clip, prompt, title)
            self.neg = b.text(self.clip, negative, "Negative prompt")

    def vision(self, b: Builder, picture: Out, crop: str = "center") -> Out:
        cv = b.add("CLIPVisionLoader", title="Picture encoder", clip_name="clip_vision_h.safetensors")[0]
        return b.add("CLIPVisionEncode", crop=crop, clip_vision=cv, image=picture)[0]


def experts(b: Builder, kind: str, shift: float = 8) -> tuple[Out, Out]:
    """A Wan 2.2 Fun pair (kind: camera or control): the high-noise and the low-noise model."""
    out = []
    for noise in ("high", "low"):
        unet = b.add("UNETLoader", title=f"Wan 2.2 Fun {kind.capitalize()} {noise}-noise model",
                     unet_name=f"wan2.2_fun_{kind}_{noise}_noise_14B_fp8_scaled.safetensors", weight_dtype="default")[0]
        out.append(b.add("ModelSamplingSD3", model=unet, shift=shift)[0])
    return out[0], out[1]


def two_experts(b: Builder, pair: tuple[Out, Out], pos: Out, neg: Out, latent: Out, steps: int = 20, cfg: float = 3.5) -> Out:
    """Half the steps by the high-noise model, half by the low-noise one, at full guidance."""
    high, low = pair
    ks = dict(noise_seed=0, steps=steps, cfg=cfg, sampler_name="euler", scheduler="simple")
    a = b.add("KSamplerAdvanced", title="Motion (high-noise model)", model=high, positive=pos, negative=neg, latent_image=latent, add_noise="enable",
              start_at_step=0, end_at_step=steps // 2, return_with_leftover_noise="enable", **ks)
    return b.add("KSamplerAdvanced", title="Detail (low-noise model)", model=low, positive=pos, negative=neg, latent_image=a[0], add_noise="disable",
                 start_at_step=steps // 2, end_at_step=10000, return_with_leftover_noise="disable", **ks)[0]


def frames_up_to(b: Builder, frames: Out, most: int = 81) -> Out:
    """How many frames of a video to use: all of them, at most `most`, as 4 × n + 1 (what Wan makes)."""
    n = b.add("GetImageSize", title="Frames in the video", image=frames)[2]
    return b.add("ComfyMathExpression", title="Length", expression=f"min({most}, a - (a - 1) % 4)", **{"values.a": n})[1]
