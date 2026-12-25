"""Kandinsky 5 Lite (Kandinsky Lab): a 2B video model, prompts in English or Russian. The settings of ComfyUI's own
Kandinsky 5 templates: 50 steps at CFG 5 (euler ancestral, beta), shift 5, 121 frames at 24 frames a second, 768×512.
From words, the authors' model distilled to 16 steps without CFG: a sixth of the work. There is none from a picture."""
from __future__ import annotations

from app.graph import Out

from ..templates import Builder

# the negative prompt of the model's authors' own examples (it counts: Kandinsky samples at CFG 5)
NEGATIVE = "Static, 2D cartoon, cartoon, 2d animation, paintings, images, worst quality, low quality, ugly, deformed, walking backwards"
MODELS = {
    "kandinsky5lite_t2v_distilled16steps_5s.safetensors": (
        "diffusion_models", "https://huggingface.co/kandinskylab/Kandinsky-5.0-T2V-Lite-distilled16steps-5s/resolve/main/model/kandinsky5lite_t2v_distilled16steps_5s.safetensors"),
    "kandinsky5lite_i2v_5s.safetensors": ("diffusion_models", "https://huggingface.co/kandinskylab/Kandinsky-5.0-I2V-Lite-5s/resolve/main/model/kandinsky5lite_i2v_5s.safetensors"),
    "hunyuan_video_vae_bf16.safetensors": ("vae", "https://huggingface.co/Kijai/HunyuanVideo_comfy/resolve/main/hunyuan_video_vae_bf16.safetensors"),
    "qwen_2.5_vl_7b_fp8_scaled.safetensors": (
        "text_encoders", "https://huggingface.co/Comfy-Org/HunyuanVideo_1.5_repackaged/resolve/main/split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors"),
    "clip_l.safetensors": ("text_encoders", "https://huggingface.co/comfyanonymous/flux_text_encoders/resolve/main/clip_l.safetensors"),
}


def video(b: Builder, kind: str, prompt: str, picture: Out | None = None) -> Out:
    """kind: t2v or i2v. The frames of a video from the prompt, or from a first picture too."""
    unet = b.add("UNETLoader", title="Kandinsky 5 model", unet_name=f"kandinsky5lite_{'t2v_distilled16steps' if kind == 't2v' else 'i2v'}_5s.safetensors", weight_dtype="default")[0]
    clip = b.add("DualCLIPLoader", title="Kandinsky 5 text encoders", clip_name1="qwen_2.5_vl_7b_fp8_scaled.safetensors", clip_name2="clip_l.safetensors",
                 type="kandinsky5", device="default")[0]
    vae = b.add("VAELoader", title="Kandinsky 5 VAE", vae_name="hunyuan_video_vae_bf16.safetensors")[0]
    model = b.add("ModelSamplingSD3", model=unet, shift=5)[0]
    with b.stage("Prompt"):
        pos, neg = b.text(clip, prompt, "Prompt"), b.text(clip, NEGATIVE, "Negative prompt")
    with b.stage("Size and length"):
        if picture is None:
            width, height = b.add("PrimitiveInt", title="Width", value=768)[0], b.add("PrimitiveInt", title="Height", value=512)[0]
        else:
            picture = b.add("ImageScaleToTotalPixels", title="Video size: the picture's shape", image=picture, upscale_method="lanczos",
                            megapixels=0.375, resolution_steps=32)[0]
            size = b.add("GetImageSize", title="Video size", image=picture)
            width, height = size[0], size[1]
        v = b.add("Kandinsky5ImageToVideo", title="Size and length", width=width, height=height, length=121, batch_size=1, positive=pos,
                  negative=neg, vae=vae, **({"start_image": picture} if picture is not None else {}))
    with b.stage("Generate"):
        lat = b.add("KSampler", model=model, positive=v[0], negative=v[1], latent_image=v[2], seed=0, denoise=1,
                    **(dict(steps=16, cfg=1, sampler_name="euler", scheduler="simple") if kind == "t2v"
                       else dict(steps=50, cfg=5, sampler_name="euler_ancestral", scheduler="beta")))[0]
        if picture is not None:  # the first frame put back as it was, and the frames after it matched to it
            lat = b.add("ReplaceVideoLatentFrames", title="First frame, as given", index=0, destination=lat, source=v[3])[0]
            lat = b.add("NormalizeVideoLatentStart", start_frame_count=4, reference_frame_count=5, latent=lat)[0]
        return b.add("VAEDecode", samples=lat, vae=vae)[0]
