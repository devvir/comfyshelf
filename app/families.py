"""Model families: how to recognise them, and the text-to-image workflow ComfyShelf creates for each.

A family is what decides the workflow: loaders, text encoder, sampler setup. Pony and Illustrious
are SDXL underneath; Krea 2 is its own model. Recipes follow ComfyUI's official templates, in API
format, written to ComfyUI's user/default/workflows/shelf/<Family>/ the first time a family with
models needs one. From then on that file is the workflow: edit it in ComfyUI and export it over
the same name to change it.

Artifacts are the shared files a recipe needs (text encoders, VAEs) and the optional speed/quality
LoRAs a family offers as on/off switches: matched by name against what ComfyUI has, with a
download link when they're missing.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field

HF = "https://huggingface.co"


@dataclass(frozen=True)
class Artifact:
    file: str           # the name ComfyUI's templates use
    kind: str           # text encoder, VAE, LoRA
    folder: str         # ComfyUI models folder
    alike: str          # regex: the same file under another name
    url: str


@dataclass(frozen=True)
class Lora:
    key: str
    label: str
    artifact: Artifact
    strength: float = 1.0
    default_on: bool = False


@dataclass(frozen=True)
class Recipe:
    graph: dict          # API graph, "{model}" where the model file goes
    model: str           # the model file ComfyUI's template uses (written when you have none of this kind)


@dataclass(frozen=True)
class Family:
    key: str
    label: str           # also the shelf folder name
    style: str           # "tags" (CLIP prompts) or "natural" (language model encoders)
    names: str           # regex on model folder / file names
    size: tuple[int, int]  # native size; other sizes keep their aspect at this area
    loras: tuple[Lora, ...] = ()
    recipes: dict = field(default_factory=dict)  # workflow name -> Recipe


T5_FP8 = Artifact("t5xxl_fp8_e4m3fn_scaled.safetensors", "text encoder", "text_encoders", r"t5xxl|t5-?v1_1-?xxl",
                  f"{HF}/comfyanonymous/flux_text_encoders/blob/main/t5xxl_fp8_e4m3fn_scaled.safetensors")
T5_FP16 = Artifact("t5xxl_fp16.safetensors", "text encoder", "text_encoders", r"t5xxl",
                   f"{HF}/comfyanonymous/flux_text_encoders/blob/main/t5xxl_fp16.safetensors")
CLIP_L = Artifact("clip_l.safetensors", "text encoder", "text_encoders", r"^clip[-_]?l\b",
                  f"{HF}/comfyanonymous/flux_text_encoders/blob/main/clip_l.safetensors")
AE = Artifact("ae.safetensors", "VAE", "vae", r"^ae\b|flux.*vae|vae.*flux",
              f"{HF}/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors")
QWEN3_4B = Artifact("qwen_3_4b.safetensors", "text encoder", "text_encoders", r"qwen[-_]?3[-_]?4b(?!.*vl)",
                    f"{HF}/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors")
QWEN25_VL = Artifact("qwen_2.5_vl_7b_fp8_scaled.safetensors", "text encoder", "text_encoders", r"qwen[-_]?2\.?5[-_]?vl[-_]?7b",
                     f"{HF}/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors")
QWEN_VAE = Artifact("qwen_image_vae.safetensors", "VAE", "vae", r"qwen[-_]?image[-_]?vae",
                    f"{HF}/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors")
QWEN3VL_4B = Artifact("qwen3vl_4b_fp8_scaled.safetensors", "text encoder", "text_encoders", r"qwen[-_]?3[-_]?vl[-_]?4b",
                      f"{HF}/Comfy-Org/Krea-2")
ARTIFACTS = {a.file: a for a in (T5_FP8, T5_FP16, CLIP_L, AE, QWEN3_4B, QWEN25_VL, QWEN_VAE, QWEN3VL_4B)}

DMD2 = Lora("dmd2", "DMD2", Artifact("dmd2_sdxl_4step_lora_fp16.safetensors", "LoRA", "loras", r"dmd2", f"{HF}/tianweiy/DMD2"))
HYPER_CHROMA = Lora("hyper", "Hyper low-step", Artifact("Hyper-Chroma-low-step-LoRA.safetensors", "LoRA", "loras", r"hyper.*chroma.*low[-_]?step",
                    f"{HF}/silveroxides/Chroma-LoRA-Experiments/blob/main/hyper-low-step/Hyper-Chroma-low-step-LoRA.safetensors"), default_on=True)
RESCALED_CFG = Lora("rescaled_cfg", "Rescaled CFG", Artifact("chroma-unlocked-rescaled_cfg_LoRA-rank_16-fp32.safetensors", "LoRA", "loras",
                    r"rescaled[-_]?cfg", f"{HF}/silveroxides/Chroma-LoRA-Experiments/blob/main/chroma-unlocked-rescaled_cfg_LoRA-rank_16-fp32.safetensors"),
                    default_on=True)
FLUX_TURBO = Lora("turbo", "Turbo Alpha (for dev)", Artifact("FLUX.1-Turbo-Alpha.safetensors", "LoRA", "loras", r"flux.*turbo[-_]?alpha|turbo[-_]?alpha",
                  f"{HF}/alimama-creative/FLUX.1-Turbo-Alpha/resolve/main/diffusion_pytorch_model.safetensors"))
QWEN_LIGHTNING = Lora("lightning", "Lightning 8-step", Artifact("Qwen-Image-Lightning-8steps-V1.0.safetensors", "LoRA", "loras",
                      r"qwen.*lightning", f"{HF}/lightx2v/Qwen-Image-Lightning"))


def _sd(size: int, steps: int, cfg: float, sampler: str, scheduler: str, gl: bool = False) -> dict:
    g = {
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "{model}"}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": size, "height": size, "batch_size": 1}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["4", 1]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["4", 1]}},
        "3": {"class_type": "KSampler", "inputs": {"seed": 0, "steps": steps, "cfg": cfg, "sampler_name": sampler, "scheduler": scheduler, "denoise": 1.0,
                                                   "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "ComfyShelf", "images": ["8", 0]}},
    }
    if gl:  # SDXL's own encoder: separate G and L prompts, and the size conditioning
        for nid in ("6", "7"):
            g[nid] = {"class_type": "CLIPTextEncodeSDXL", "inputs": {"text_g": "", "text_l": "", "clip": ["4", 1], "width": size, "height": size,
                                                                     "crop_w": 0, "crop_h": 0, "target_width": size, "target_height": size}}
    return g


def _dit(unet: str, clip: dict, vae: str, steps: int, cfg: float, sampler: str, scheduler: str, *, size=1024, shift=None,
         negative=True, guidance=None, latent="EmptySD3LatentImage", tokenizer=False) -> dict:
    """UNETLoader + text encoder + VAE + KSampler: Flux, Z-Image, Qwen-Image, Krea 2."""
    model = ["10", 0]
    g = {"10": {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}},
         "11": clip,
         "12": {"class_type": "VAELoader", "inputs": {"vae_name": vae}}}
    if shift is not None:
        g["15"] = {"class_type": "ModelSamplingAuraFlow", "inputs": {"shift": shift, "model": model}}
        model = ["15", 0]
    g["6"] = {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["11", 0]}}
    pos = ["6", 0]
    if guidance is not None:
        g["13"] = {"class_type": "FluxGuidance", "inputs": {"guidance": guidance, "conditioning": pos}}
        pos = ["13", 0]
    if negative:
        g["7"] = {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["11", 0]}}
    else:
        g["7"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["6", 0]}}
    g["5"] = {"class_type": latent, "inputs": {"width": size, "height": size, "batch_size": 1}}
    g["3"] = {"class_type": "KSampler", "inputs": {"seed": 0, "steps": steps, "cfg": cfg, "sampler_name": sampler, "scheduler": scheduler,
                                                   "denoise": 1.0, "model": model, "positive": pos, "negative": ["7", 0], "latent_image": ["5", 0]}}
    g["8"] = {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["12", 0]}}
    g["9"] = {"class_type": "SaveImage", "inputs": {"filename_prefix": "ComfyShelf", "images": ["8", 0]}}
    return g


def _clip(name: str, type_: str) -> dict:
    return {"class_type": "CLIPLoader", "inputs": {"clip_name": name, "type": type_, "device": "default"}}


def _aio(steps: int, cfg: float, sampler: str, scheduler: str, *, shift=None, guidance=None, size=1024) -> dict:
    """An all-in-one checkpoint (model, text encoder and VAE in one file) without a negative prompt."""
    g = {"4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "{model}"}}}
    model = ["4", 0]
    if shift is not None:
        g["15"] = {"class_type": "ModelSamplingAuraFlow", "inputs": {"shift": shift, "model": model}}
        model = ["15", 0]
    g["6"] = {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["4", 1]}}
    pos = ["6", 0]
    if guidance is not None:
        g["13"] = {"class_type": "FluxGuidance", "inputs": {"guidance": guidance, "conditioning": pos}}
        pos = ["13", 0]
    g["7"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["6", 0]}}
    g["5"] = {"class_type": "EmptySD3LatentImage", "inputs": {"width": size, "height": size, "batch_size": 1}}
    g["3"] = {"class_type": "KSampler", "inputs": {"seed": 0, "steps": steps, "cfg": cfg, "sampler_name": sampler, "scheduler": scheduler,
                                                   "denoise": 1.0, "model": model, "positive": pos, "negative": ["7", 0], "latent_image": ["5", 0]}}
    g["8"] = {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}}
    g["9"] = {"class_type": "SaveImage", "inputs": {"filename_prefix": "ComfyShelf", "images": ["8", 0]}}
    return g


CHROMA = {  # ComfyUI's Chroma template: SamplerCustomAdvanced, CFGGuider, BasicScheduler, flow shift 1
    "10": {"class_type": "UNETLoader", "inputs": {"unet_name": "{model}", "weight_dtype": "default"}},
    "15": {"class_type": "ModelSamplingAuraFlow", "inputs": {"shift": 1.0, "model": ["10", 0]}},
    "11": _clip(T5_FP8.file, "chroma"),
    "16": {"class_type": "T5TokenizerOptions", "inputs": {"min_padding": 0, "min_length": 0, "clip": ["11", 0]}},
    "12": {"class_type": "VAELoader", "inputs": {"vae_name": AE.file}},
    "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["16", 0]}},
    "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["16", 0]}},
    "17": {"class_type": "CFGGuider", "inputs": {"cfg": 3.5, "model": ["15", 0], "positive": ["6", 0], "negative": ["7", 0]}},
    "18": {"class_type": "RandomNoise", "inputs": {"noise_seed": 0}},
    "19": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
    "20": {"class_type": "BasicScheduler", "inputs": {"scheduler": "beta", "steps": 26, "denoise": 1.0, "model": ["15", 0]}},
    "5": {"class_type": "EmptySD3LatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
    "3": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["18", 0], "guider": ["17", 0], "sampler": ["19", 0],
                                                            "sigmas": ["20", 0], "latent_image": ["5", 0]}},
    "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["12", 0]}},
    "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "ComfyShelf", "images": ["8", 0]}},
}

R = Recipe
FAMILIES: dict[str, Family] = {f.key: f for f in (
    Family("sd15", "SD1.5", "tags", r"sd[-_ ]?1\.?5|sd15|v1-5", (512, 512),
           recipes={"txt2img": R(_sd(512, 25, 7.0, "euler_ancestral", "normal"), "v1-5-pruned-emaonly-fp16.safetensors")}),
    Family("sdxl", "SDXL", "tags", r"sdxl|pony|illustrious|noob|xl(?![a-z])", (1024, 1024), loras=(DMD2,),
           recipes={"txt2img": R(_sd(1024, 30, 6.0, "dpmpp_2m", "karras"), "sd_xl_base_1.0.safetensors"),
                    "txt2img-gl": R(_sd(1024, 30, 6.0, "dpmpp_2m", "karras", gl=True), "sd_xl_base_1.0.safetensors")}),
    Family("flux", "Flux", "natural", r"flux(?![-_ .]?2)", (1024, 1024), loras=(FLUX_TURBO,),
           recipes={"txt2img": R(_dit("{model}", {"class_type": "DualCLIPLoader", "inputs": {"clip_name1": CLIP_L.file, "clip_name2": T5_FP16.file,
                                                                                           "type": "flux", "device": "default"}},
                                      AE.file, 20, 1.0, "euler", "simple", negative=False, guidance=3.5), "flux1-dev.safetensors"),
                    "txt2img-aio": R(_aio(20, 1.0, "euler", "simple", guidance=3.5), "flux1-dev-fp8.safetensors")}),
    Family("chroma", "Chroma", "natural", r"chroma", (1024, 1024), loras=(HYPER_CHROMA, RESCALED_CFG),
           recipes={"txt2img": R(CHROMA, "Chroma1-HD-fp8mixed.safetensors")}),
    Family("zimage", "Z-Image", "natural", r"z[-_ ]?image", (1024, 1024),
           recipes={"txt2img": R(_dit("{model}", _clip(QWEN3_4B.file, "lumina2"), AE.file, 8, 1.0, "res_multistep", "simple", shift=3.0, negative=False),
                                 "z_image_turbo_bf16.safetensors"),
                    "txt2img-aio": R(_aio(8, 1.0, "res_multistep", "simple", shift=3.0), "z_image_turbo_aio_fp8.safetensors")}),
    Family("qwen_image", "Qwen-Image", "natural", r"qwen[-_ ]?image", (1328, 1328), loras=(QWEN_LIGHTNING,),
           recipes={"txt2img": R(_dit("{model}", _clip(QWEN25_VL.file, "qwen_image"), QWEN_VAE.file, 20, 4.0, "euler", "simple", size=1328, shift=3.1),
                                 "qwen_image_fp8_e4m3fn.safetensors")}),
    Family("krea2", "Krea2", "natural", r"krea[-_ ]?2", (1024, 1024),
           recipes={"txt2img": R(_dit("{model}", _clip(QWEN3VL_4B.file, "krea2"), QWEN_VAE.file, 8, 1.0, "euler", "simple",
                                      negative=False, latent="EmptyLatentImage"), "krea2_turbo_fp8_scaled.safetensors")}),
)}
# families ComfyShelf recognises in workflows but has no recipe for
OTHER_LABELS = {"sd3": "SD3", "hidream": "HiDream", "lumina2": "Lumina 2", "wan": "Wan", "flux2": "Flux 2", "other": "Other"}
# text encoder loader "type" -> family
CLIP_TYPES = {"chroma": "chroma", "flux": "flux", "flux2": "flux2", "qwen_image": "qwen_image", "krea2": "krea2", "sd3": "sd3",
              "hidream": "hidream", "wan": "wan", "sdxl": "sdxl", "stable_diffusion": "sd15"}
# when matching names: specific families before the loose SDXL pattern ("xl")
MATCH_ORDER = ["krea2", "chroma", "zimage", "qwen_image", "flux", "sd15", "sdxl"]


def label(family: str | None) -> str:
    f = FAMILIES.get(family or "")
    return f.label if f else OTHER_LABELS.get(family or "other", family or "Other")


def match(text: str) -> str | None:
    """The family a folder or file name says, if any."""
    t = text.lower()
    for k in MATCH_ORDER:
        if re.search(FAMILIES[k].names, t):
            return k
    return None


def of_file(name: str | None) -> str | None:
    """A model or LoRA file's family: from its folder when it names one (Chroma/, SDXL/, Pony/,
    SD1.5/...), else from the file name when that says so."""
    parts = (name or "").replace("\\", "/").split("/")
    for folder in parts[:-1]:
        fam = match(folder)
        if fam:
            return fam
    return match(parts[-1])


def recipe(family: str, name: str) -> dict:
    return copy.deepcopy(FAMILIES[family].recipes[name].graph)


# loaders: what kind of model file each loads. Diffusion model loaders are interchangeable.
CHECKPOINT, DIFFUSION = "checkpoint", "diffusion"
MODEL_LOADERS = (("CheckpointLoaderSimple", "ckpt_name", CHECKPOINT), ("UNETLoader", "unet_name", DIFFUSION),
                 ("UnetLoaderGGUF", "unet_name", DIFFUSION))
GGUF_OF = {"UNETLoader": "UnetLoaderGGUF", "CLIPLoader": "CLIPLoaderGGUF", "DualCLIPLoader": "DualCLIPLoaderGGUF"}


def loader_kind(class_type: str) -> str:
    return CHECKPOINT if class_type.startswith("Checkpoint") else DIFFUSION


def find(wanted: str, have: list[str], alike: str | None = None) -> str | None:
    """The wanted file among yours: the same name (in any subfolder), else one named alike."""
    base = lambda f: f.replace("\\", "/").rsplit("/", 1)[-1]
    same = [f for f in have if base(f).lower() == wanted.lower()]
    if same:
        return same[0]
    if not alike:
        return None
    cands = [f for f in have if re.search(alike, base(f), re.I)]
    if not cands:
        return None
    import difflib
    return max(cands, key=lambda f: difflib.SequenceMatcher(None, base(f).lower(), wanted.lower()).ratio())
