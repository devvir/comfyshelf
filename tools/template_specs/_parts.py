"""The pieces templates are built from: each family's loaders and sampling, the passes people chain (hires,
detailers, model upscales) and the video models. Settings are each family's usual ones (the app's recipes for
SDXL and Z-Image, ComfyUI's own templates for Wan 2.2)."""
from __future__ import annotations

from pathlib import Path

from app import prompting
from app.graph import Out

from ..templates import Builder

SDXL = "sd_xl_base_1.0.safetensors"
UPSCALER = "4x-UltraSharp.safetensors"
SDXL_NEGATIVE = "lowres, blurry, bad anatomy, bad hands, extra fingers, missing fingers, deformed, watermark, text, jpeg artifacts"
# Wan's default negative prompt, from the model's authors, as they wrote it (in Chinese), and in English. At CFG 1 (the
# 4-step templates) a negative prompt is not used at all, so those show the English one, which can be read and
# changed. Where it is used (CFG above 1), the authors' own text: an English one was not compared with it.
WAN_NEGATIVE_ZH = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，"
                   "多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走")
WAN_NEGATIVE = ("oversaturated colors, overexposed, static, blurry details, subtitles, style, artwork, painting, still image, "
                "dull gray overall, worst quality, low quality, JPEG artifacts, ugly, mutilated, extra fingers, poorly drawn hands, "
                "poorly drawn face, deformed, disfigured, malformed limbs, fused fingers, motionless scene, cluttered background, "
                "three legs, crowded background, walking backwards")


def cut_out(b: Builder, picture: Out, model: Out, name: str) -> Out:
    """Who is in a picture, on plain grey: what is behind them says nothing to a model that takes them as a reference."""
    size = b.add("GetImageSize", title=f"{name}: size", image=picture)
    plain = b.add("EmptyImage", title=f"{name}: plain", width=size[0], height=size[1], batch_size=1, color=0x9A9A9A)[0]
    mask = b.add("RemoveBackground", title=f"{name}: who is in it", bg_removal_model=model, image=picture)[0]
    return b.add("ImageCompositeMasked", title=f"{name}: cut out", destination=plain, source=picture, x=0, y=0, resize_source=False, mask=mask)[0]


class Family:
    """What a pass needs from a model family: its model, text encoder, VAE and sampling, and its prompts."""

    def __init__(self, model: Out, clip: Out, vae: Out, pos: Out, neg: Out, sampling: dict):
        self.model, self.clip, self.vae, self.pos, self.neg, self.sampling = model, clip, vae, pos, neg, sampling


def sdxl(b: Builder, prompt: str | Out, negative: str = SDXL_NEGATIVE, named: str = "") -> Family:
    """named: "SDXL " where another family's prompt is in the same template."""
    ck = b.add("CheckpointLoaderSimple", title="SDXL model", ckpt_name=SDXL)
    with b.stage("Prompt"):
        pos = b.text(ck[1], prompt, f"{named}prompt" if named else "Prompt")
        neg = b.text(ck[1], negative, f"{named}negative prompt" if named else "Negative prompt")
    return Family(ck[0], ck[1], ck[2], pos, neg, {"steps": 30, "cfg": 6.0, "sampler_name": "dpmpp_2m", "scheduler": "karras"})


def zimage(b: Builder, prompt: str | Out, named: str = "") -> Family:
    """Z-Image Turbo: 8 steps at CFG 1 (distilled), so the negative prompt is an empty conditioning."""
    unet = b.add("UNETLoader", title="Z-Image model", unet_name="z_image_turbo_bf16.safetensors", weight_dtype="default")
    clip = b.add("CLIPLoader", clip_name="qwen_3_4b.safetensors", type="lumina2", device="default")
    vae = b.add("VAELoader", vae_name="ae.safetensors")
    model = b.add("ModelSamplingAuraFlow", model=unet[0], shift=3)
    with b.stage("Prompt"):
        pos = b.text(clip[0], prompt, f"{named}prompt" if named else "Prompt")
        neg = b.add("ConditioningZeroOut", conditioning=pos)[0]
    return Family(model[0], clip[0], vae[0], pos, neg, {"steps": 8, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple"})


def generate(b: Builder, f: Family, width: int, height: int, latent: str = "EmptyLatentImage") -> Out:
    size = b.add(latent, title="Size", width=width, height=height, batch_size=1)
    s = b.add("KSampler", model=f.model, positive=f.pos, negative=f.neg, latent_image=size[0], seed=0, denoise=1.0, **f.sampling)
    return b.add("VAEDecode", samples=s[0], vae=f.vae)[0]


def model_upscale(b: Builder, img: Out, times: float, title: str = "Upscale model") -> Out:
    """The upscale model (4×), then a resize to times the size it was given (lanczos)."""
    m = b.add("UpscaleModelLoader", title=title, model_name=UPSCALER)
    up = b.add("ImageUpscaleWithModel", upscale_model=m[0], image=img)
    return b.add("ImageScaleBy", image=up[0], upscale_method="lanczos", scale_by=times / 4)[0]


def redraw(b: Builder, f: Family, img: Out, denoise: float, tiled: bool = False, **sampling) -> Out:
    """A pass over the whole picture at a low denoise: detail added, the picture kept. Tiled VAE for large sizes."""
    if tiled:
        lat = b.add("VAEEncodeTiled", pixels=img, vae=f.vae, tile_size=1024, overlap=64, temporal_size=64, temporal_overlap=8)
    else:
        lat = b.add("VAEEncode", pixels=img, vae=f.vae)
    s = b.add("KSampler", model=f.model, positive=f.pos, negative=f.neg, latent_image=lat[0], seed=0, denoise=denoise,
              **{**f.sampling, **sampling})
    if tiled:
        return b.add("VAEDecodeTiled", samples=s[0], vae=f.vae, tile_size=1024, overlap=64, temporal_size=64, temporal_overlap=8)[0]
    return b.add("VAEDecode", samples=s[0], vae=f.vae)[0]


def detail(b: Builder, f: Family, img: Out, what: str, denoise: float, guide: int = 1024) -> Out:
    """FaceDetailer (Impact Pack): each face or hand found is redrawn larger, then pasted back."""
    det = b.add("UltralyticsDetectorProvider", title=f"{what.capitalize()} detector",
                model_name="bbox/face_yolov8m.pt" if what == "face" else "bbox/hand_yolov8s.pt")
    s = f.sampling
    return b.add("FaceDetailer", title=f"Fix {what}s", image=img, model=f.model, clip=f.clip, vae=f.vae, positive=f.pos, negative=f.neg,
                 bbox_detector=det[0], guide_size=guide, guide_size_for=True, max_size=guide, seed=0, steps=min(s["steps"], 20) if s["cfg"] > 1 else s["steps"],
                 cfg=s["cfg"], sampler_name=s["sampler_name"], scheduler=s["scheduler"], denoise=denoise, feather=5, noise_mask=True,
                 force_inpaint=True, bbox_threshold=0.5, bbox_dilation=10 if what == "face" else 20, bbox_crop_factor=3.0,
                 sam_detection_hint="center-1", sam_dilation=0, sam_threshold=0.93, sam_bbox_expansion=0, sam_mask_hint_threshold=0.7,
                 sam_mask_hint_use_negative="False", drop_size=10, wildcard="", cycle=1, inpaint_model=False, noise_mask_feather=20,
                 tiled_encode=False, tiled_decode=False)[0]


# ---------------------------------------------------------------- the prompt helper (app/prompting)
def your_words(b: Builder, text: str) -> Out:
    """What you want, in any language, once: each model's prompt is written from it."""
    with b.stage("Your words"):
        return b.add("PrimitiveStringMultiline", title="Your words", value=text)[0]


def helper_model(b: Builder) -> Out:
    """The prompt helper's language model: Qwen3-4B, the same file as Z-Image's text encoder."""
    return b.add("CLIPLoader", title="Prompt helper model", clip_name=prompting.MODEL, type=prompting.CLIP_TYPE, device="default")[0]


def write(b: Builder, llm: Out, words: Out, style: str, title: str) -> Out:
    """Your words written as a prompt in a style (app/prompting/styles), by the language model. ComfyShelf fills in
    what it learned from your corrections ({learned:...}); the prompt written is shown on the canvas."""
    st = prompting._parse(Path(prompting.__file__).parent / "styles" / f"{style}.md")
    with b.stage("Write the prompts"):
        how = b.add("PrimitiveStringMultiline", title=f"{title}: style ({st.label})", value=f"{st.instructions}\n\n{{learned:{style}}}")
        t = b.add("TextGenerateV2", title=title, clip=llm, prompt=words, max_length=prompting.MAX_TOKENS, sampling_mode="on",
                  **{"sampling_mode.temperature": 0.4, "sampling_mode.top_k": 40, "sampling_mode.top_p": 0.9, "sampling_mode.min_p": 0.05,
                     "sampling_mode.repetition_penalty": 1.05, "sampling_mode.presence_penalty": 0.0, "sampling_mode.seed": 0},
                  thinking=False, use_default_template=True, mtp="auto", system_prompt=how[0])
        b.add("PreviewAny", title=f"{title}: result", source=t[0])
        return t[0]


STORY = """You split a story into {n} parts for a video that is made one part at a time. Each part becomes a clip of
about five seconds that starts where the part before ends.

Rules:
- Exactly {n} parts, in the order things happen, each with about the same amount of action.
- Each part is one continuous action that fits in five seconds: no cuts, no jumps in time or place.
- A story with fewer moments than parts is slowed down: one action spreads over several parts. A story with more
  moments than parts joins the small steps.
- Each part says what moves, how, and what the camera does. Describe how something looks only when it changes.
- Keep everything the story asks for, in the story's own language. Add nothing new.

Answer with the parts only, one line each, every line starting with its number: "Part 1:", "Part 2:" and so on."""


def story_parts(b: Builder, llm: Out, words: Out, n: int) -> list[Out]:
    """Your story split into n parts of about five seconds each, by the language model; each part's words."""
    with b.stage("Split the story"):
        how = b.add("PrimitiveStringMultiline", title="Split the story: instructions", value=STORY.format(n=n))
        t = b.add("TextGenerateV2", title="The story in parts", clip=llm, prompt=words, max_length=min(4096, 100 + 90 * n), sampling_mode="on",
                  **{"sampling_mode.temperature": 0.4, "sampling_mode.top_k": 40, "sampling_mode.top_p": 0.9, "sampling_mode.min_p": 0.05,
                     "sampling_mode.repetition_penalty": 1.05, "sampling_mode.presence_penalty": 0.0, "sampling_mode.seed": 0},
                  thinking=False, use_default_template=True, mtp="auto", system_prompt=how[0])
        b.add("PreviewAny", title="The story in parts: result", source=t[0])
        return [b.add("RegexExtract", title=f"Part {k}", string=t[0], regex_pattern=rf"^\W*Parte?\s*{k}\b\W*(.+)$", mode="First Group",
                      case_insensitive=True, multiline=True, dotall=False, group_index=1)[0] for k in range(1, n + 1)]


def match_colours(b: Builder, frames: Out, start: Out, title: str, strength: float = 1.0) -> Out:
    """A part's colours brought back to those of the picture it started from (ComfyUI's ColorTransfer, mkl_lab). A
    video made from a picture comes out of the VAE and the 4-step LoRA a little warmer and more saturated, and from
    part to part that adds up. The change is worked out once and applied to every frame alike (target_frame): the
    drift goes, and what changes within the part (the light, what comes into view) stays. It is worked out on the
    first frame the part made, not on its frame 0: frame 0 is the picture itself again, so its colours already match
    and nothing was corrected, while the frames after it jump in colour (the seam of an extension). The first new
    frame shows the same moment as the picture, so the change that takes it back to the picture is the jump alone.
    Matched frame by frame to one picture, every frame was forced to that picture's colours, whatever it showed.

    strength: how much of the change is applied; at 0 the node passes the frames on untouched. The change rests on one
    made frame: when that frame is not like the ones after it (Wan can flash for its first frames), every frame of
    the part is moved by the wrong amount. Extend therefore leaves it off unless asked."""
    return b.add("ColorTransfer", title=title, image_target=frames, image_ref=start, method="mkl_lab", source_stats="target_frame",
                 strength=strength, **{"source_stats.target_index": 1})[0]


def continue_colours(b: Builder, part: Out, video: Out, title: str, first: int = 1, frames: int = 4) -> Out:
    """A new part of a video given the colours the video ends on (ShelfContinueColours, engine/comfyshelf_video/colour.py).
    Wan draws what it makes with a little more contrast and colour than the picture it is given: inside a clip nobody
    sees it, at a seam the look steps in the middle of the playback. The step is measured on frames of the part
    (from `first`, this many) against frames of the video that show the same thing (video), and taken out of every
    frame of the part alike."""
    return b.add("ShelfContinueColours", title=title, part=part, video=video, first=first, frames=frames, strength=1.0)[0]


def in_parts(b: Builder, w: "Wan", prompts: list[Out], start: Out, width: Out | int, height: Out | int) -> Out:
    """A video made a part at a time (Wan 2.2 image to video, 81 frames each): each part starts from the last frame
    of the part before, with its own prompt, its colours brought back to those of the frame it started from; the parts
    joined into one video once, at the end: joined part by part, each join copied every frame so far again, and a
    story of ten parts held about thirty copies of its first part in memory."""
    pieces = []
    for i, pos in enumerate(prompts, 1):
        with b.stage(f"Part {i}"):
            v = b.add("WanImageToVideo", title=f"Part {i}: size and length", positive=pos, negative=w.neg, vae=w.vae, start_image=start,
                      width=width, height=height, length=81, batch_size=1)
            frames = match_colours(b, w.sample(b, v[0], v[1], v[2]), start, f"Part {i}: colours of its first picture")
            start = b.add("ImageFromBatch", title=f"Part {i}: last frame", image=frames, batch_index=-1, length=1)[0]
            # its first frame is the last one of the part before: left out
            pieces.append(frames if i == 1 else b.add("ImageFromBatch", title=f"Part {i}: without its first frame", image=frames, batch_index=1,
                                                       length=4096)[0])
    if len(pieces) == 1:
        return pieces[0]
    with b.stage("Save"):
        return b.add("BatchImagesNode", title="The parts, one after another", **{f"images.image{k}": x for k, x in enumerate(pieces)})[0]


def story_video(b: Builder, n: int) -> None:
    """A story in your words, split into n parts by the prompt helper, each part's prompt written from it, and the
    video made a part at a time from the first picture (in_parts)."""
    words = your_words(b, "Una mujer sentada junto a la ventana deja el libro y sonríe. Se levanta, abre la ventana y mira la calle "
                          "mientras la cortina se mueve con el viento.")
    llm = helper_model(b)
    parts = story_parts(b, llm, words, n)
    prompts = [write(b, llm, p, "video", f"Part {k} prompt") for k, p in enumerate(parts, 1)]
    w = Wan(b, "i2v", prompts[0])
    with b.stage("Prompt"):
        encoded = [w.pos] + [b.text(w.clip, p, f"Part {k} prompt") for k, p in enumerate(prompts[1:], 2)]
    with b.stage("Picture"):
        start, _ = load_image(b, "First frame")
        start, width, height = video_size(b, start)
    save_video(b, in_parts(b, w, encoded, start, width, height), 16)


def soft_edges(b: Builder, mask: Out, grow: int, blur: int) -> tuple[Out, Out]:
    """A mask a little wider (to draw in), and the same with blurred edges (to blend the new part back): no seam."""
    wide = b.add("GrowMask", title="Mask, a little wider", mask=mask, expand=grow, tapered_corners=True)[0]
    pic = b.add("MaskToImage", mask=wide)
    blurred = b.add("ImageBlur", title="Soft edges", image=pic[0], blur_radius=blur, sigma=blur / 2)
    return wide, b.add("ImageToMask", image=blurred[0], channel="red")[0]


def inpaint(b: Builder, f: Family, img: Out, mask: Out, denoise: float, grow: int = 8, blur: int = 12) -> Out:
    """The masked part drawn again (any checkpoint: InpaintModelConditioning), then blended back with soft edges; the
    rest of the picture is the original's, pixel for pixel."""
    wide, soft = soft_edges(b, mask, grow, blur)
    cond = b.add("InpaintModelConditioning", positive=f.pos, negative=f.neg, vae=f.vae, pixels=img, mask=wide, noise_mask=True)
    s = b.add("KSampler", model=f.model, positive=cond[0], negative=cond[1], latent_image=cond[2], seed=0, denoise=denoise, **f.sampling)
    out = b.add("VAEDecode", samples=s[0], vae=f.vae)
    return b.add("ImageCompositeMasked", title="Back into the picture", destination=img, source=out[0], x=0, y=0, resize_source=False, mask=soft)[0]


def keep(b: Builder, img: Out, label: str) -> Out:
    """The picture as it is at this point, kept as an artifact of the final image (ComfyShelf's Keep as artifact):
    out of the gallery, beside the image, to compare the steps."""
    b.add("ShelfArtifact", title=f"Keep: {label}", images=img, label=label, filename_prefix="artifacts/ComfyShelf")
    return img


def save(b: Builder, img: Out) -> None:
    with b.stage("Save"):
        b.add("SaveImage", images=img, filename_prefix="ComfyShelf")


def load_image(b: Builder, title: str = "Image", name: str = "example.png") -> tuple[Out, Out]:
    n = b.add("LoadImage", title=title, image=name)
    return n[0], n[1]


def video_size(b: Builder, image: Out, megapixels: float = 0.38) -> tuple[Out, Out, Out]:
    """The picture resized to about the pixels a video model was trained on (0.38 MP is Wan's 832×480), keeping its
    shape, both sides a multiple of 16; and that width and height, so the video takes the picture's shape instead of
    cropping it to a fixed one. Returns (picture, width, height)."""
    img = b.add("ImageScaleToTotalPixels", title="Video size: the picture's shape", image=image, upscale_method="lanczos",
                megapixels=megapixels, resolution_steps=16)[0]
    size = b.add("GetImageSize", title="Video size", image=img)
    return img, size[0], size[1]


# ---------------------------------------------------------------- Wan 2.2
class Wan:
    """Wan 2.2 14B: two experts, one for the first (high-noise) steps and one for the rest (low-noise), each with
    its lightx2v LoRA so the whole video takes 4 steps at CFG 1 instead of 20 at CFG 3.5."""

    def __init__(self, b: Builder, kind: str, prompt: str | Out, shift: float = 5, full_high: bool = False,
                 more: list[tuple[str, str, float]] = ()):
        """full_high: the high-noise model is also kept without its LoRA (self.full_high), for sample_varied.
        more: LoRAs on both experts after the 4-step one: (title, file with {noise} for high or low, or {NOISE} for
        HIGH or LOW, strength)."""
        lora = "v1.1" if kind == "t2v" else "v1"
        clip = b.add("CLIPLoader", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default")
        self.vae = b.add("VAELoader", vae_name="wan_2.1_vae.safetensors")[0]
        self.experts = []
        for noise in ("high", "low"):
            unet = b.add("UNETLoader", title=f"Wan {noise}-noise model", unet_name=f"wan2.2_{kind}_{noise}_noise_14B_fp8_scaled.safetensors", weight_dtype="default")
            if noise == "high" and full_high:  # the same weights, without the LoRA: loaded once
                self.full_high = b.add("ModelSamplingSD3", title="Wan high-noise model, full steps", model=unet[0], shift=shift)[0]
            fast = b.add("LoraLoaderModelOnly", title=f"4-step LoRA ({noise} noise)", model=unet[0],
                         lora_name=f"wan2.2_{kind}_lightx2v_4steps_lora_{lora}_{noise}_noise.safetensors", strength_model=1.0)
            model = fast[0]
            for title, file, strength in more:
                model = b.add("LoraLoaderModelOnly", title=f"{title} ({noise} noise)", model=model,
                              lora_name=file.format(noise=noise, NOISE=noise.upper()), strength_model=strength)[0]
            self.experts.append(b.add("ModelSamplingSD3", model=model, shift=shift)[0])
        self.clip = clip[0]
        with b.stage("Prompt"):
            self.pos = b.text(clip[0], prompt, "Prompt")
            self.neg = b.text(clip[0], WAN_NEGATIVE, "Negative prompt (used by the full steps)" if full_high else "Negative prompt (not used at CFG 1)")

    def sample(self, b: Builder, pos: Out, neg: Out, latent: Out, fps: int = 16) -> Out:
        """The 4 steps: 2 by the high-noise expert, 2 by the low-noise one; then the frames as a video."""
        return decode_video(b, self.denoise(b, pos, neg, latent), self.vae)

    def denoise(self, b: Builder, pos: Out, neg: Out, latent: Out) -> Out:
        """The 4 steps, as latent frames (a part that the next part continues from)."""
        high, low = self.experts
        a = b.add("KSamplerAdvanced", model=high, positive=pos, negative=neg, latent_image=latent, add_noise="enable", noise_seed=0,
                  steps=4, cfg=1.0, sampler_name="euler", scheduler="simple", start_at_step=0, end_at_step=2, return_with_leftover_noise="enable")
        z = b.add("KSamplerAdvanced", model=low, positive=pos, negative=neg, latent_image=a[0], add_noise="disable", noise_seed=0,
                  steps=4, cfg=1.0, sampler_name="euler", scheduler="simple", start_at_step=2, end_at_step=10000, return_with_leftover_noise="disable")
        return z[0]

    def sample_varied(self, b: Builder, pos: Out, neg: Out, latent: Out, steps: int = 8, full: int = 2, fast_high: int = 2, cfg: float = 3.5) -> Out:
        """More variety and closer to the prompt, at about twice the time of sample(): the motion is decided in the
        first steps, by the high-noise model, so those run without the speed-up LoRA and with real guidance (CFG,
        which also makes the negative prompt count). The LoRA versions then finish fast: the high-noise model for a
        few steps, the low-noise model for the rest. The three samplers share one schedule of `steps`."""
        high, low = self.experts
        ks = dict(noise_seed=0, steps=steps, sampler_name="euler", scheduler="simple")
        a = b.add("KSamplerAdvanced", title="1. Motion, full steps", model=self.full_high, positive=pos, negative=neg, latent_image=latent,
                  add_noise="enable", cfg=cfg, start_at_step=0, end_at_step=full, return_with_leftover_noise="enable", **ks)
        m = b.add("KSamplerAdvanced", title="2. Motion, sped up", model=high, positive=pos, negative=neg, latent_image=a[0],
                  add_noise="disable", cfg=1.0, start_at_step=full, end_at_step=full + fast_high, return_with_leftover_noise="enable", **ks)
        z = b.add("KSamplerAdvanced", title="3. Detail, sped up", model=low, positive=pos, negative=neg, latent_image=m[0],
                  add_noise="disable", cfg=1.0, start_at_step=full + fast_high, end_at_step=10000, return_with_leftover_noise="disable", **ks)
        return decode_video(b, z[0], self.vae)


def decode_video(b: Builder, latent: Out, vae: Out) -> Out:
    """The frames, decoded in tiles of the picture: the last step of a video needs far less memory this way. Never
    in pieces of time (temporal_size: more frames than a clip has): the VAE makes each frame from those before it,
    so a second piece starts cold, and its first frames differ in contrast and sharpness: a flash near the fourth
    second of every 5 s clip, when it was 64 frames at once."""
    return b.add("VAEDecodeTiled", samples=latent, vae=vae, tile_size=512, overlap=64, temporal_size=4096, temporal_overlap=8)[0]


def smoother(b: Builder, frames: Out, times: int = 2) -> Out:
    """Times the frames (FILM frame interpolation): smoother motion at that many times the frame rate."""
    with b.stage("Smoother motion"):
        m = b.add("FrameInterpolationModelLoader", model_name="film_net_fp16.safetensors")
        return b.add("FrameInterpolate", interp_model=m[0], images=frames, multiplier=times)[0]


def load_video(b: Builder, title: str = "Video", seconds: float = 0.0) -> tuple[Out, Out, Out]:
    """A video's frames, its sound and its frame rate. seconds: only the video's first seconds are decoded (a step
    that uses its first 81 frames at most), so a long video is not held whole in memory for them."""
    v = b.add("LoadVideo", title=title, file="example.mp4")
    if seconds:
        v = b.add("Video Slice", title=f"{title}: its first seconds", video=v[0], start_time=0.0, duration=seconds, strict_duration=False)
    c = b.add("GetVideoComponents", video=v[0])
    return c[0], c[1], c[2]


def video_part(b: Builder, video: Out, start: float, seconds: float, title: str) -> Out:
    """Only the frames of part of a video, decoded: from start (seconds; below 0, counted from the end) for this many
    seconds (0: to the end). ComfyUI's Trim Video seeks to them, so a long video is not decoded whole, and does not sit
    in memory as full-size frames, for the few frames a step needs (Extend's last frame)."""
    part = b.add("Video Slice", title=title, video=video, start_time=start, duration=seconds, strict_duration=False)[0]
    return b.add("GetVideoComponents", video=part)[0]


def save_video(b: Builder, frames: Out, fps: float | Out, audio: Out | None = None) -> None:
    with b.stage("Save"):
        v = b.add("CreateVideo", images=frames, fps=fps, **({"audio": audio} if audio is not None else {}))
        b.add("SaveVideo", video=v[0], filename_prefix="video/ComfyShelf", format="auto", **{"format.codec": "auto"})
