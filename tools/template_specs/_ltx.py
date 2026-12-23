"""LTX (Lightricks): video and its sound made together, in one model. Versions 2, 2.3 and 2.5, with the settings of
ComfyUI's own LTX templates.

The usual recipe has two passes: the video is made at half the size in 8 steps, enlarged 2× by a latent upscale
model, then finished at full size in 3 more steps. First frame to last frame is one pass at full size, the two
pictures pinned as guides. Widths and heights are multiples of 64 (the half size, of 32); a length of
seconds × 24 + 1 frames fits LTX's 8 × n + 1."""
from __future__ import annotations

from dataclasses import dataclass

from app.graph import Out

from ..templates import Builder

HF = "https://huggingface.co"
MODELS = {
    "ltx-2-19b-distilled.safetensors": ("checkpoints", f"{HF}/Lightricks/LTX-2/resolve/main/ltx-2-19b-distilled.safetensors"),
    "ltx-2-spatial-upscaler-x2-1.0.safetensors": ("latent_upscale_models", f"{HF}/Lightricks/LTX-2/resolve/main/ltx-2-spatial-upscaler-x2-1.0.safetensors"),
    "ltx-2-19b-dev-fp8.safetensors": ("checkpoints", f"{HF}/Lightricks/LTX-2/resolve/main/ltx-2-19b-dev-fp8.safetensors"),
    "ltx-2-19b-distilled-lora-384.safetensors": ("loras", f"{HF}/Lightricks/LTX-2/resolve/main/ltx-2-19b-distilled-lora-384.safetensors"),
    "ltx-2-19b-ic-lora-canny-control.safetensors": ("loras", f"{HF}/Lightricks/LTX-2-19b-IC-LoRA-Canny-Control/resolve/main/ltx-2-19b-ic-lora-canny-control.safetensors"),
    "ltx-2-19b-ic-lora-depth-control.safetensors": ("loras", f"{HF}/Lightricks/LTX-2-19b-IC-LoRA-Depth-Control/resolve/main/ltx-2-19b-ic-lora-depth-control.safetensors"),
    "lotus-depth-d-v1-1.safetensors": ("diffusion_models", f"{HF}/Comfy-Org/lotus/resolve/main/lotus-depth-d-v1-1.safetensors"),
    "vae-ft-mse-840000-ema-pruned.safetensors": ("vae", f"{HF}/stabilityai/sd-vae-ft-mse-original/resolve/main/vae-ft-mse-840000-ema-pruned.safetensors"),
    "gemma_3_12B_it_fp4_mixed.safetensors": ("text_encoders", f"{HF}/Comfy-Org/ltx-2/resolve/main/split_files/text_encoders/gemma_3_12B_it_fp4_mixed.safetensors"),
    "ltx-2.3-22b-dev-fp8.safetensors": ("checkpoints", f"{HF}/Lightricks/LTX-2.3-fp8/resolve/main/ltx-2.3-22b-dev-fp8.safetensors"),
    "ltx_2.3_22b_distilled_1.1_lora_dynamic_fro09_avg_rank_111_bf16.safetensors": (
        "loras", f"{HF}/Comfy-Org/ltx-2.3/resolve/main/split_files/loras/ltx_2.3_22b_distilled_1.1_lora_dynamic_fro09_avg_rank_111_bf16.safetensors"),
    "ltx-2.3-spatial-upscaler-x2-1.1.safetensors": ("latent_upscale_models", f"{HF}/Lightricks/LTX-2.3/resolve/main/ltx-2.3-spatial-upscaler-x2-1.1.safetensors"),
    "ltx-2.3-id-lora-talkvid-3k.safetensors": ("loras", f"{HF}/Comfy-Org/ltx-2.3/resolve/main/split_files/loras/ltx-2.3-id-lora-talkvid-3k.safetensors"),
    "ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors": (
        "diffusion_models", f"{HF}/Lightricks/LTX-2.5/resolve/main/diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors"),
    "gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors": (
        "text_encoders", f"{HF}/Lightricks/LTX-2.5/resolve/main/text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors"),
    "ltx-2.5-video-vae-bf16.safetensors": ("vae", f"{HF}/Lightricks/LTX-2.5/resolve/main/vae/ltx-2.5-video-vae-bf16.safetensors"),
    "ltx-2.5-audio-vae-bf16.safetensors": ("vae", f"{HF}/Lightricks/LTX-2.5/resolve/main/vae/ltx-2.5-audio-vae-bf16.safetensors"),
    "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors": (
        "latent_upscale_models", f"{HF}/Lightricks/LTX-2.5/resolve/main/latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"),
}

NEGATIVE = "pc game, console game, video game, cartoon, childish, ugly"
NEGATIVE_BETWEEN = ("blurry, out of focus, overexposed, underexposed, low contrast, washed out colors, excessive noise, grainy texture, "
                    "poor lighting, flickering, motion blur, distorted proportions, unnatural skin tones, deformed facial features")
FULL = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"  # the 8 steps of the first pass
FPS = 24


@dataclass(frozen=True)
class Version:
    name: str
    model: str
    text_encoder: str
    upscaler: str
    finish: str  # the 3 steps of the second pass, at full size
    samplers: tuple[str, str]  # first pass, second pass
    samplers_picture: tuple[str, str]  # the same, from a picture
    lora: str = ""  # a distilled LoRA on the model (LTX-2.3: half strength, as Lightricks' templates)
    split: bool = False  # LTX-2.5: model, text encoder and the two VAEs are separate files


VERSIONS = {
    "2": Version("LTX-2", "ltx-2-19b-distilled.safetensors", "gemma_3_12B_it_fp4_mixed.safetensors", "ltx-2-spatial-upscaler-x2-1.0.safetensors",
                 "0.909375, 0.725, 0.421875, 0.0", ("euler_ancestral", "euler_ancestral"), ("euler", "gradient_estimation")),
    "2.3": Version("LTX-2.3", "ltx-2.3-22b-dev-fp8.safetensors", "gemma_3_12B_it_fp4_mixed.safetensors", "ltx-2.3-spatial-upscaler-x2-1.1.safetensors",
                   "0.85, 0.7250, 0.4219, 0.0", ("euler", "euler"), ("euler", "euler"),
                   lora="ltx_2.3_22b_distilled_1.1_lora_dynamic_fro09_avg_rank_111_bf16.safetensors"),
    "2.5": Version("LTX-2.5", "ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors",
                   "gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors",
                   "0.85, 0.7250, 0.4219, 0.0", ("euler_ancestral", "euler_ancestral"), ("euler_ancestral", "euler_ancestral"), split=True),
}


def picture_size(b: Builder, image: Out, megapixels: float = 0.88) -> tuple[Out, Out, Out]:
    """The picture resized to about the pixels LTX makes (0.88 MP is 1280×720), keeping its shape, both sides a
    multiple of 64; and that width and height. Returns (picture, width, height)."""
    img = b.add("ImageScaleToTotalPixels", title="Video size: the picture's shape", image=image, upscale_method="lanczos",
                megapixels=megapixels, resolution_steps=64)[0]
    size = b.add("GetImageSize", title="Video size", image=img)
    return img, size[0], size[1]


def fixed_size(b: Builder, width: int = 1280, height: int = 704) -> tuple[Out, Out]:
    return b.add("PrimitiveInt", title="Width", value=width)[0], b.add("PrimitiveInt", title="Height", value=height)[0]


class LTX:
    """One LTX version's models and prompts, and the ways to make a video with them."""

    def __init__(self, b: Builder, version: str, prompt: str, negative: str = NEGATIVE, lora: tuple[str, float] | None = None):
        """lora: a LoRA on the model besides the version's own (file, strength)."""
        v = self.v = VERSIONS[version]
        if v.split:
            self.model = b.add("UNETLoader", title=f"{v.name} model", unet_name=v.model, weight_dtype="default")[0]
            clip = b.add("CLIPLoader", title=f"{v.name} text encoder", clip_name=v.text_encoder, type="ltxv", device="default")[0]
            self.vae = b.add("VAELoader", title=f"{v.name} video VAE", vae_name="ltx-2.5-video-vae-bf16.safetensors")[0]
            self.audio_vae = b.add("VAELoader", title=f"{v.name} audio VAE", vae_name="ltx-2.5-audio-vae-bf16.safetensors")[0]
        else:
            ck = b.add("CheckpointLoaderSimple", title=f"{v.name} model", ckpt_name=v.model)
            self.model, self.vae = ck[0], ck[2]
            clip = b.add("LTXAVTextEncoderLoader", title=f"{v.name} text encoder", text_encoder=v.text_encoder, ckpt_name=v.model, device="default")[0]
            self.audio_vae = b.add("LTXVAudioVAELoader", title=f"{v.name} audio VAE", ckpt_name=v.model)[0]
        if v.lora:
            self.model = b.add("LoraLoaderModelOnly", title=f"{v.name} distilled LoRA", lora_name=v.lora, strength_model=0.5, model=self.model)[0]
        if lora:
            self.model = b.add("LoraLoaderModelOnly", title="LoRA", lora_name=lora[0], strength_model=lora[1], model=self.model)[0]
        self.clip = clip
        with b.stage("Prompt"):
            self.pos = b.text(clip, prompt, "Prompt")
            self.neg = b.text(clip, negative, "Negative prompt")

    # ------------------------------------------------------------ the pieces
    def length(self, b: Builder, seconds: int = 5, title: str = "Seconds") -> tuple[Out, Out, Out]:
        """The video's length from its seconds: (frames, frames per second as a float, and as a whole number).
        title: "Seconds" is the length New task offers; a part's own length is named otherwise (fixed)."""
        s = b.add("PrimitiveInt", title=title, value=seconds)[0]
        fps = b.add("PrimitiveInt", title="Frames per second", value=FPS)[0]
        frames = b.add("ComfyMathExpression", title="Frames", expression="a * b + 1", **{"values.a": s, "values.b": fps})[1]
        rate = b.add("ComfyMathExpression", title="Frame rate", expression="a", **{"values.a": fps})
        return frames, rate[0], rate[1]

    def conditioning(self, b: Builder, fps: Out, pos: Out | None = None, neg: Out | None = None) -> tuple[Out, Out]:
        c = b.add("LTXVConditioning", frame_rate=fps, positive=pos or self.pos, negative=neg or self.neg)
        return c[0], c[1]

    def guider(self, b: Builder, pos: Out, neg: Out, title: str, model: Out | None = None) -> Out:
        if self.v.split:
            return b.add("LTXVDualCFGGuider", title=title, video_cfg=1, audio_cfg=1, model=model or self.model, positive=pos, negative=neg)[0]
        return b.add("CFGGuider", title=title, cfg=1, model=model or self.model, positive=pos, negative=neg)[0]

    def sample(self, b: Builder, guider: Out, sampler: str, sigmas: str, latent: Out, title: str) -> Out:
        noise = b.add("RandomNoise", title=f"{title}: noise", noise_seed=0)[0]
        how = b.add("KSamplerSelect", title=f"{title}: sampler", sampler_name=sampler)[0]
        steps = b.add("ManualSigmas", title=f"{title}: steps", sigmas=sigmas)[0]
        return b.add("SamplerCustomAdvanced", title=title, noise=noise, guider=guider, sampler=how, sigmas=steps, latent_image=latent)[0]

    def sound(self, b: Builder, frames: Out, fps: Out, audio: Out | None = None, seconds: Out | None = None) -> Out:
        """The sound's latent: empty (made with the video), or a given sound kept as it is (no noise on it)."""
        if audio is None:
            return b.add("LTXVEmptyLatentAudio", title="Sound", frames_number=frames, frame_rate=fps, batch_size=1, audio_vae=self.audio_vae)[0]
        cut = b.add("TrimAudioDuration", title="The sound, as long as the video", audio=audio, start_index=0, duration=seconds)[0]
        lat = b.add("LTXVAudioVAEEncode", title="Sound", audio=cut, audio_vae=self.audio_vae)[0]
        keep = b.add("SolidMask", title="Sound: kept as it is", value=0, width=512, height=512)[0]
        return b.add("SetLatentNoiseMask", samples=lat, mask=keep)[0]

    def decode(self, b: Builder, video: Out, audio: Out) -> tuple[Out, Out]:
        frames = b.add("VAEDecodeTiled", samples=video, vae=self.vae, tile_size=768, overlap=64, temporal_size=4096, temporal_overlap=4)[0]
        return frames, b.add("LTXVAudioVAEDecode", samples=audio, audio_vae=self.audio_vae)[0]

    # ------------------------------------------------------------ the flows
    def video(self, b: Builder, width: Out, height: Out, seconds: int = 5, picture: Out | None = None, audio: Out | None = None,
              pos: Out | None = None, neg: Out | None = None, model: Out | None = None, timing: tuple[Out, Out, Out] | None = None,
              part: str = "") -> tuple[Out, Out, Out]:
        """Text or a first picture (and a given sound) to video, in two passes: (frames, sound, frame rate).
        picture: one frame, or the last frames of a part before (the video goes on from them). timing: the length
        worked out already (length()), for a video made in parts; part: the part's name, before its stages'."""
        v = self.v
        st = (lambda name: f"{part}: {name[0].lower()}{name[1:]}") if part else (lambda name: name)  # noqa: E731
        with b.stage(st("Size and length")):
            frames, fps, fps_int = timing or self.length(b, seconds)
            secs = b.add("ComfyMathExpression", title="Seconds of sound", expression="(a - 1) / b", **{"values.a": frames, "values.b": fps_int})[0]
            half_w = b.add("ComfyMathExpression", title="Half width", expression="a / 2", **{"values.a": width})[1]
            half_h = b.add("ComfyMathExpression", title="Half height", expression="a / 2", **{"values.a": height})[1]
        first, second = v.samplers_picture if picture is not None else v.samplers
        with b.stage(st("Generate at half size")):
            p, n = self.conditioning(b, fps, pos, neg)
            lat = b.add("EmptyLTXVLatentVideo", title="Video at half size", width=half_w, height=half_h, length=frames, batch_size=1)[0]
            if picture is not None:
                picture = b.add("LTXVPreprocess", title="First frame, as video compresses it", img_compression=18, image=picture)[0]
                lat = b.add("LTXVImgToVideoInplace", title="First frame", strength=0.7, bypass=False, vae=self.vae, image=picture, latent=lat)[0]
            snd = self.sound(b, frames, fps_int, audio, secs)
            av = b.add("LTXVConcatAVLatent", video_latent=lat, audio_latent=snd)[0]
            out = self.sample(b, self.guider(b, p, n, "Half size: guidance", model), first, FULL, av, "Half size")
            parts = b.add("LTXVSeparateAVLatent", av_latent=out)
        with b.stage(st("Finish at full size")):
            up_model = b.add("LatentUpscaleModelLoader", title=f"{v.name} 2× upscale model", model_name=v.upscaler)[0]
            big = b.add("LTXVLatentUpsampler", title="Enlarged 2×", samples=parts[0], upscale_model=up_model, vae=self.vae)[0]
            if picture is not None:
                big = b.add("LTXVImgToVideoInplace", title="First frame, full size", strength=1, bypass=False, vae=self.vae, image=picture, latent=big)[0]
            crop = b.add("LTXVCropGuides", positive=p, negative=n, latent=parts[0])
            av = b.add("LTXVConcatAVLatent", video_latent=big, audio_latent=parts[1])[0]
            out = self.sample(b, self.guider(b, crop[0], crop[1], "Full size: guidance", model), second, v.finish, av, "Full size")
            parts = b.add("LTXVSeparateAVLatent", av_latent=out)
            images, sound = self.decode(b, parts[0], parts[1])
        return images, sound, fps

    def between(self, b: Builder, first: Out, last: Out, width: Out, height: Out, seconds: int = 5) -> tuple[Out, Out, Out]:
        """A video from the first frame to the last, in one pass at full size: (frames, sound, frame rate)."""
        with b.stage("Size and length"):
            frames, fps, fps_int = self.length(b, seconds)
            last = b.add("ImageScale", title="Last frame, at the video's size", image=last, upscale_method="lanczos", width=width, height=height,
                         crop="center")[0]
        with b.stage("Generate"):
            p, n = self.conditioning(b, fps)
            lat = b.add("EmptyLTXVLatentVideo", title="Video", width=width, height=height, length=frames, batch_size=1)[0]
            g = b.add("LTXVAddGuide", title="First frame", frame_idx=0, strength=0.7, positive=p, negative=n, vae=self.vae, latent=lat,
                      image=b.add("LTXVPreprocess", img_compression=18, image=first)[0])
            g = b.add("LTXVAddGuide", title="Last frame", frame_idx=-1, strength=0.7, positive=g[0], negative=g[1], vae=self.vae, latent=g[2],
                      image=b.add("LTXVPreprocess", img_compression=18, image=last)[0])
            av = b.add("LTXVConcatAVLatent", video_latent=g[2], audio_latent=self.sound(b, frames, fps_int))[0]
            out = self.sample(b, self.guider(b, g[0], g[1], "Guidance"), "euler_ancestral", FULL, av, "Video")
            parts = b.add("LTXVSeparateAVLatent", av_latent=out)
            crop = b.add("LTXVCropGuides", positive=g[0], negative=g[1], latent=parts[0])
            images, sound = self.decode(b, crop[2], parts[1])
        return images, sound, fps


# ---------------------------------------------------------------- long videos, in parts
PART_SECONDS = 8   # a part: 193 frames at 24 a second
OVERLAP = 9        # frames a part starts from: the last of the part before (two of LTX's latent frames)


def choose_parts(default: int) -> dict:
    """What New task offers: how many parts, and what each adds (the window shows the video's length)."""
    first = PART_SECONDS * FPS + 1
    return {"default": default, "min": 1, "max": 12, "first": first, "step": first - OVERLAP, "fps": FPS}


def long_video(b: Builder, prompts: list[str]) -> None:
    """A long video with sound from a picture, a part at a time: each part starts from the last frames of the part
    before (its motion goes on), with its own prompt. The frames they share are crossfaded (ShelfJoinParts), and the
    sound of each part follows the sound so far."""
    m = LTX(b, "2.5", prompts[0])
    with b.stage("Prompt"):
        encoded = [m.pos] + [b.text(m.clip, p, f"Part {k} prompt") for k, p in enumerate(prompts[1:], 2)]
    with b.stage("Picture"):
        from ._parts import load_image
        img, _ = load_image(b, "First frame")
        img, width, height = picture_size(b, img)
    with b.stage("Size and length"):
        timing = m.length(b, PART_SECONDS, "Seconds of each part")
    pieces, sound = [], None
    start = img
    for i, pos in enumerate(encoded, 1):
        frames, snd, fps = m.video(b, width, height, picture=start, pos=pos, timing=timing, part=f"Part {i}")
        with b.stage(f"Part {i}: join"):
            pieces.append(frames)
            if sound is None:
                sound = snd
            else:
                rest = b.add("TrimAudioDuration", title=f"Part {i}: sound after the frames it shares", audio=snd,
                             start_index=OVERLAP / FPS, duration=10000.0)[0]
                sound = b.add("AudioConcat", title=f"Sound of parts 1 to {i}", audio1=sound, audio2=rest, direction="after")[0]
            start = b.add("ImageFromBatch", title=f"Part {i}: last frames", image=frames, batch_index=-OVERLAP, length=OVERLAP)[0]
    with b.stage("Save"):  # every part at once (joined part after part, each join copied the video so far again)
        video = pieces[0] if len(pieces) == 1 else b.add("ShelfJoinParts", title="The parts, their shared frames crossfaded", overlap=OVERLAP,
                                                         **{f"part_{k}": x for k, x in enumerate(pieces, 1)})[0]
    from ._parts import save_video
    save_video(b, video, timing[1], sound)
