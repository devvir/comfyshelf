"""Reusable steps of image workflows, built on graph.Graph: each takes what came before (the Parts of a
workflow and the image so far) and adds its nodes. A job is a list of steps (enhance.py: face, textures,
upscale; more as the app grows), never a hand-written graph.

Parts: the pieces a pass works with: the model, the text encoder (CLIP), the VAE, the prompt's conditioning
(positive, negative), the model family, and the sampling settings to start from.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from . import comfymeta, families
from .anatomy import Anatomy
from .comfymeta import CONDITIONING_FOLLOW
from .generate import GenError
from .graph import Graph, Node, Out, is_link


StepError = GenError  # what a step can't do, said as a job's reason


@dataclass(frozen=True)
class Parts:
    model: Out
    clip: Out | None
    vae: Out
    positive: Out
    negative: Out | None
    family: str | None
    sampling: dict = field(default_factory=dict)  # seed, steps, cfg, sampler_name, scheduler


def _clip(a: Anatomy) -> Out | None:
    """The text encoder (CLIP) behind the positive prompt."""
    cur, seen = a.positive_link, set()
    while is_link(cur) and str(cur[0]) not in seen:
        seen.add(str(cur[0]))
        inp = a.nodes.get(str(cur[0]), {}).get("inputs", {})
        if is_link(inp.get("clip")):
            return Out.of(inp["clip"])
        cur = next((inp[k] for k in ("positive",) + CONDITIONING_FOLLOW if is_link(inp.get(k))), None)
    return None


def _vae(a: Anatomy) -> Out | None:
    """The VAE decoding the image (FaceDetailer, in an enhanced image, takes it itself)."""
    own = a.nodes[a.sampler]["inputs"].get("vae")
    if is_link(own):
        return Out.of(own)
    return next((Out.of(n["inputs"]["vae"]) for n in a.nodes.values()
                 if n["class_type"].startswith("VAEDecode") and is_link(n["inputs"].get("vae"))), None)


def parts_of(graph: dict) -> Parts:
    """The pieces of an image's own workflow a second pass reuses (its loaders, LoRAs and prompt encoders)."""
    a = Anatomy(graph)
    for link, what in ((a.model_link, "model"), (a.positive_link, "prompt")):
        if not is_link(link):
            raise StepError(f"The image's workflow has no {what} that ComfyShelf can find.")
    vae = _vae(a)
    if vae is None:
        raise StepError("The image's workflow has no VAE that ComfyShelf can find.")
    num = lambda v, d, t: t(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else d  # noqa: E731
    sampler, scheduler = a.value("sampler"), a.value("scheduler")
    return Parts(model=Out.of(a.model_link), clip=_clip(a), vae=vae, positive=Out.of(a.positive_link),
                 negative=Out.of(a.negative_link) if is_link(a.negative_link) else None, family=a.family,
                 sampling={"seed": num(a.value("seed"), 0, int), "steps": num(a.value("steps"), 20, int), "cfg": num(a.value("cfg"), 1.0, float),
                           "sampler_name": sampler if isinstance(sampler, str) else "euler",
                           "scheduler": scheduler if isinstance(scheduler, str) else "simple"})


# ---------------------------------------------------------------- steps
def checkpoint(g: Graph, file: str, loras: list[dict]) -> tuple[Out, Out, Out]:
    """A checkpoint with LoRAs ([{name, strength}]) on its model and encoder: (model, clip, vae)."""
    ck = g.add("CheckpointLoaderSimple", ckpt_name=file)
    model, clip = ck[0], ck[1]
    for lo in loras:
        n = g.add("LoraLoader", model=model, clip=clip, lora_name=lo["name"], strength_model=lo["strength"], strength_clip=lo["strength"])
        model, clip = n[0], n[1]
    return model, clip, ck[2]


def encode(g: Graph, clip: Out, src: dict, size: tuple[int, int]) -> tuple[Out, Out]:
    """The image's prompt (and negative) typed by this encoder: SDXL's two prompts kept apart when they differ."""
    m = comfymeta.parse_graph(src)
    pg, pl = m["positive_g"], m["positive_l"]
    if pg is not None and pl and comfymeta.normalize_text(pg) != comfymeta.normalize_text(pl):
        w, h = size
        pos = g.add("CLIPTextEncodeSDXL", clip=clip, text_g=pg, text_l=pl, width=w, height=h, crop_w=0, crop_h=0,
                    target_width=w, target_height=h)
    else:
        pos = g.add("CLIPTextEncode", text=m["positive"] or "", clip=clip)
    return pos[0], g.add("CLIPTextEncode", text=m["negative"] or "", clip=clip)[0]


def other_model(g: Graph, src: dict, p: Parts, file: str, loras: list[dict], sampling: dict, size: tuple[int, int],
                family: str) -> Parts:
    """Another checkpoint does the pass: its model, its encoder typing the image's prompt, its VAE, its sampling."""
    model, clip, vae = checkpoint(g, file, loras)
    pos, neg = encode(g, clip, src, size)
    return replace(p, model=model, clip=clip, vae=vae, positive=pos, negative=neg, family=family or "sdxl",
                   sampling={**p.sampling, **sampling})


def conditioning(g: Graph, p: Parts, add: str) -> tuple[Out, Out]:
    """The prompt's conditioning, with words added in their own encoder; the negative (zeroed when there's none)."""
    pos = p.positive
    neg = p.negative or g.add("ConditioningZeroOut", conditioning=pos)[0]
    if add.strip():
        if p.clip is None:
            raise StepError("Words cannot be added to this image's prompt.")
        words = g.add("CLIPTextEncode", text=add.strip(), clip=p.clip)
        pos = g.add("ConditioningConcat", conditioning_to=pos, conditioning_from=words)[0]
    return pos, neg


def load_image(g: Graph, name: str) -> Out:
    """An image in ComfyUI's input folder."""
    return g.add("LoadImage", image=name)[0]


def face(g: Graph, p: Parts, img: Out, sampling: dict, add: str, detector: str, spec: dict | None) -> Out:
    """FaceDetailer: each face found redrawn larger, then pasted back. spec: its definition, for the inputs
    left at ComfyUI's defaults."""
    if p.clip is None:
        raise StepError("The image's workflow has no text encoder that ComfyShelf can find.")
    pos, neg = conditioning(g, p, add)
    det = g.add("UltralyticsDetectorProvider", model_name=detector)
    side = max(512, round(families.native_area(p.family) ** 0.5 / 8) * 8) if p.family in families.FAMILIES else 1024
    inputs = defaults(spec or {}, {"image": img.link(), "model": p.model.link(), "clip": p.clip.link(), "vae": p.vae.link(),
                                   "positive": pos.link(), "negative": neg.link(), "bbox_detector": det[0].link(), "guide_size": side, **sampling})
    inputs["max_size"] = max(inputs.get("max_size") or 0, side)
    if detector.startswith("segm/"):  # a detector that outlines what it finds (people): the outline is what is redrawn
        inputs["segm_detector_opt"] = det[1].link()
    return g.add("FaceDetailer", **inputs)[0]


def resize(g: Graph, img: Out, size: tuple[int, int], scale: float, upscaler: str | None) -> tuple[Out, tuple[int, int]]:
    """scale× (sides a multiple of 8): through the upscale model if one is given, then a lanczos resize to the size."""
    if scale == 1:
        return img, size
    w, h = (max(64, round(x * scale / 8) * 8) for x in size)
    if upscaler:
        m = g.add("UpscaleModelLoader", model_name=upscaler)
        img = g.add("ImageUpscaleWithModel", upscale_model=m, image=img)[0]
    return g.add("ImageScale", image=img, upscale_method="lanczos", width=w, height=h, crop="disabled")[0], (w, h)


def img2img(g: Graph, p: Parts, img: Out, sampling: dict, add: str) -> Out:
    """A low-denoise pass over the whole image."""
    pos, neg = conditioning(g, p, add)
    lat = g.add("VAEEncode", pixels=img, vae=p.vae)
    ks = g.add("KSampler", model=p.model, positive=pos, negative=neg, latent_image=lat, **sampling)
    return g.add("VAEDecode", samples=ks, vae=p.vae)[0]


def inpaint(g: Graph, p: Parts, img: Out, mask: Out, sampling: dict) -> Out:
    """The masked part of the image drawn again from the prompt; the rest kept as it was, pixel for pixel."""
    pos, neg = conditioning(g, p, "")
    lat = g.add("VAEEncode", pixels=img, vae=p.vae)
    noisy = g.add("SetLatentNoiseMask", samples=lat, mask=mask)
    ks = g.add("KSampler", model=p.model, positive=pos, negative=neg, latent_image=noisy, **sampling)
    new = g.add("VAEDecode", samples=ks, vae=p.vae)
    return g.add("ImageCompositeMasked", destination=img, source=new, x=0, y=0, resize_source=False, mask=mask)[0]


def save(g: Graph, img: Out, prefix: str) -> Node:
    return g.add("SaveImage", images=img, filename_prefix=prefix)


def defaults(spec: dict, given: dict) -> dict:
    """A node's required inputs at ComfyUI's defaults (lists: the first option), then the given ones."""
    out = {}
    for k, v in (spec.get("input", {}).get("required") or {}).items():
        if k in given:
            continue
        typ, opts = v[0], (v[1] if len(v) > 1 and isinstance(v[1], dict) else {})
        if "default" in opts:
            out[k] = opts["default"]
        elif isinstance(typ, list) and typ:
            out[k] = typ[0]
        elif typ == "COMBO" and opts.get("options"):
            out[k] = opts["options"][0]
        elif typ == "STRING":
            out[k] = ""
        else:
            raise StepError(f"The node {spec.get('name', 'used here')} needs an input named {k}. Update ComfyShelf for this ComfyUI version.")
    return out | given
