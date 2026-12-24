"""Model families: how to recognise them, and the text-to-image workflows ComfyShelf creates for each.

A family is what decides the workflow: loaders, text encoder, sampler setup. Pony V6 and Illustrious
are SDXL underneath; Pony V7 is AuraFlow. The recipes are API graphs in recipes/<family>/<name>.json,
built from ComfyUI's official templates by tools/recipes.py (a few are written by hand), with
"{model}" where the model file goes; recipes/index.json has each recipe's template model and where
to download the files they name. A recipe is written to ComfyUI's user/default/workflows/shelf/
<Family>/ when a family with models needs it; from then on that file is the workflow.

Artifacts here are the shared files known under other names too (T5, CLIP-L, VAEs: matched by a
pattern) and the optional speed/quality LoRAs a family offers as on/off switches.
"""
from __future__ import annotations

import copy
import functools
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

HF = "https://huggingface.co"
RECIPES = Path(__file__).parent / "recipes"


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
class Family:
    key: str
    label: str           # also the shelf folder name
    names: str           # regex on model folder / file names
    line: str = ""       # families of one line (Flux, Flux.2, Klein...): a file's name refines its folder's
    clip: tuple = ()     # text encoder loader types that say this family
    encoder: str = ""    # ...when its text encoder's file name matches this
    marker: str = ""     # ...or a node class only this family's workflows have
    note: str = ""       # what else goes by this family
    fits: dict = field(default_factory=dict)  # recipe -> regex on model file names it's the one for
    kin: dict = field(default_factory=dict)   # name -> regex: lines of their own within the family (Pony in SDXL)
    loras: tuple[Lora, ...] = ()


def _a(file, kind, folder, alike, url) -> Artifact:
    return Artifact(file, kind, folder, alike, url)


T5 = r"t5[-_]?xxl|t5[-_]?v1_1[-_]?xxl"
ARTIFACTS = {a.file: a for a in (
    _a("t5xxl_fp8_e4m3fn_scaled.safetensors", "text encoder", "text_encoders", T5, f"{HF}/comfyanonymous/flux_text_encoders/blob/main/t5xxl_fp8_e4m3fn_scaled.safetensors"),
    _a("t5xxl_fp16.safetensors", "text encoder", "text_encoders", T5, f"{HF}/comfyanonymous/flux_text_encoders/blob/main/t5xxl_fp16.safetensors"),
    _a("clip_l.safetensors", "text encoder", "text_encoders", r"^clip[-_]?l\b", f"{HF}/comfyanonymous/flux_text_encoders/blob/main/clip_l.safetensors"),
    _a("ae.safetensors", "VAE", "vae", r"^ae\b|flux[-_.]?1?.*vae|vae.*flux(?![-_.]?2)", f"{HF}/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors"),
    _a("flux2-vae.safetensors", "VAE", "vae", r"flux[-_.]?2.*vae", f"{HF}/Comfy-Org/flux2-dev/resolve/main/split_files/vae/flux2-vae.safetensors"),
    _a("qwen_3_4b.safetensors", "text encoder", "text_encoders", r"qwen[-_]?3[-_]?4b(?!.*vl)",
       f"{HF}/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors"),
    _a("qwen_2.5_vl_7b_fp8_scaled.safetensors", "text encoder", "text_encoders", r"qwen[-_]?2\.?5[-_]?vl[-_]?7b",
       f"{HF}/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors"),
    _a("qwen_image_vae.safetensors", "VAE", "vae", r"qwen[-_]?image[-_]?vae", f"{HF}/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors"),
    _a("pony_v7_text_encoder_fp16.safetensors", "text encoder", "text_encoders", r"pony.*v?7.*(text|encoder|t5)|pile[-_]?t5|aura.*t5",
       f"{HF}/purplesmartai/pony-v7-base/blob/main/text_encoder/model.fp16.safetensors"),
    _a("pony_v7_vae_fp16.safetensors", "VAE", "vae", r"pony.*v?7.*vae|sdxl[-_]?vae", f"{HF}/purplesmartai/pony-v7-base/blob/main/vae/diffusion_pytorch_model.fp16.safetensors"),
)}


def _lora(key, label, file, alike, url, **kw) -> Lora:
    return Lora(key, label, Artifact(file, "LoRA", "loras", alike, url), **kw)


DMD2 = _lora("dmd2", "DMD2", "dmd2_sdxl_4step_lora_fp16.safetensors", r"dmd2", f"{HF}/tianweiy/DMD2")
HYPER_CHROMA = _lora("hyper", "Hyper low-step", "Hyper-Chroma-low-step-LoRA.safetensors", r"hyper.*chroma.*low[-_]?step",
                     f"{HF}/silveroxides/Chroma-LoRA-Experiments/blob/main/hyper-low-step/Hyper-Chroma-low-step-LoRA.safetensors", default_on=True)
RESCALED_CFG = _lora("rescaled_cfg", "Rescaled CFG", "chroma-unlocked-rescaled_cfg_LoRA-rank_16-fp32.safetensors", r"rescaled[-_]?cfg",
                     f"{HF}/silveroxides/Chroma-LoRA-Experiments/blob/main/chroma-unlocked-rescaled_cfg_LoRA-rank_16-fp32.safetensors", default_on=True)
FLUX_TURBO = _lora("turbo", "Turbo Alpha (for dev)", "FLUX.1-Turbo-Alpha.safetensors", r"flux.*turbo[-_]?alpha|turbo[-_]?alpha",
                   f"{HF}/alimama-creative/FLUX.1-Turbo-Alpha/resolve/main/diffusion_pytorch_model.safetensors")
FLUX2_TURBO = _lora("turbo", "Turbo (8 steps)", "Flux_2-Turbo-LoRA_comfyui.safetensors", r"flux[-_.]?2.*turbo",
                    f"{HF}/ByteZSzn/Flux.2-Turbo-ComfyUI/resolve/main/Flux_2-Turbo-LoRA_comfyui.safetensors")
QWEN_LIGHTNING = _lora("lightning", "Lightning 8-step (v1)", "Qwen-Image-Lightning-8steps-V1.0.safetensors", r"qwen[-_]?image[-_]?lightning(?!.*2512)",
                       f"{HF}/lightx2v/Qwen-Image-Lightning")
QWEN_LIGHTNING_2512 = _lora("lightning_2512", "Lightning 4-step (2512)", "Qwen-Image-2512-Lightning-4steps-V1.0-fp32.safetensors", r"2512.*lightning|lightning.*2512",
                            f"{HF}/lightx2v/Qwen-Image-2512-Lightning")
ANIMA_TURBO = _lora("turbo", "Turbo", "anima-turbo-lora-v0.2.safetensors", r"anima.*turbo", "")

F = Family
_FAMILIES = (
    F("sdxl", "SDXL", r"sdxl|pony|illustrious|noob|xl(?![a-z])", clip=("sdxl",), note="Pony V6, Illustrious, NoobAI", loras=(DMD2,),
      kin={"Pony": r"pony", "Illustrious": r"illustrious", "NoobAI": r"noob"}),
    F("sd15", "SD1.5", r"sd[-_ ]?1\.?5|sd15|v1-5", clip=("stable_diffusion",)),
    F("flux", "Flux", r"flux(?![-_ .]?[23])", line="flux", clip=("flux",), note="dev, schnell, Krea dev",
      fits={"txt2img-schnell": r"schnell", "txt2img-krea": r"krea"}, loras=(FLUX_TURBO,)),
    F("flux2", "Flux.2", r"flux[-_ .]?2", line="flux", clip=("flux2",), encoder=r"mistral", note="dev", loras=(FLUX2_TURBO,)),
    F("flux2_klein9b", "Flux.2 Klein 9B", r"klein.*9b", line="flux", clip=("flux2",), encoder=r"qwen[-_]?3[-_]?8b",
      fits={"txt2img-base": r"base"}),
    F("flux2_klein4b", "Flux.2 Klein 4B", r"klein.*4b", line="flux", clip=("flux2",), encoder=r"qwen[-_]?3[-_]?4b",
      fits={"txt2img-base": r"base"}),
    F("flux3_klein", "Flux 3 Klein", r"flux[-_ .]?3", line="flux", clip=("flux3",), fits={"txt2img-base": r"base"}),
    F("chroma", "Chroma", r"chroma", line="chroma", clip=("chroma",), loras=(HYPER_CHROMA, RESCALED_CFG)),
    F("chroma_radiance", "Chroma Radiance", r"radiance", line="chroma", clip=("chroma",), marker=r"ChromaRadiance"),
    F("zimage", "Z-Image", r"z[-_ ]?image|nitro[-_ ]?fusion", clip=("lumina2",), encoder=r"qwen", note="turbo, base, NitroFusion2",
      fits={"txt2img-nf1": r"nitro[-_ ]?fusion|(?<![a-z])nf2", "txt2img-base": r"(?<![a-z])base(?![a-z])|^z_image_(bf16|fp8)"}),
    F("qwen_image", "Qwen-Image", r"qwen[-_ ]?image", line="qwen", clip=("qwen_image",), encoder=r"qwen[-_]?2\.?5[-_]?vl", note="v1, 2512",
      fits={"txt2img-2512": r"2512"}, loras=(QWEN_LIGHTNING, QWEN_LIGHTNING_2512)),
    F("qwen_image2", "Qwen-Image 2", r"qwen[-_ ]?(?:image[-_ ]?)?2(?:[._ -]?[01])?(?![\d.])", line="qwen", clip=("qwen_image",),
      encoder=r"qwen[-_]?3[-_.]?vl", marker=r"QwenImage21", note="2.0, 2.1", fits={"txt2img-turbo": r"turbo"}),
    F("krea2", "Krea2", r"krea[-_ ]?2", clip=("krea2",)),
    F("auraflow", "AuraFlow", r"aura[-_ ]?flow|pony[-_ ]?v?7", clip=("stable_diffusion",), encoder=r"pony|pile|aura", note="Pony V7"),
    F("sd35", "SD3.5", r"sd[-_ ]?3(?:\.?5)?(?!\d)|stable[-_ ]?diffusion[-_ ]?3", clip=("sd3",)),
    F("hidream", "HiDream", r"hi[-_ ]?dream", line="hidream", clip=("hidream",), marker=r"QuadrupleCLIPLoader", note="I1 full, dev, fast",
      fits={"txt2img-dev": r"dev", "txt2img-fast": r"fast"}),
    F("hidream_o1", "HiDream O1", r"hi[-_ ]?dream[-_ ]?o1", line="hidream", marker=r"HiDreamO1", fits={"txt2img-dev": r"dev"}),
    F("lumina2", "Lumina 2", r"lumina|neta[-_ ]?yume", clip=("lumina2",), encoder=r"gemma", note="NetaYume"),
    F("newbie", "NewBie", r"newbie", clip=("newbie",)),
    F("anima", "Anima", r"(?<![a-z])anima(?![a-z])", clip=("stable_diffusion",), encoder=r"qwen[-_]?3[-_]?0?\.?6b", loras=(ANIMA_TURBO,)),
    F("ernie", "ERNIE-Image", r"ernie", clip=("flux2",), encoder=r"ministral", fits={"txt2img-turbo": r"turbo"}),
    F("ideogram4", "Ideogram 4", r"ideogram", clip=("ideogram4",)),
    # every MiniMax H3 file: its image model, its video models (fl2va, ref2va) and FastH3. P-H3, ComfyUI's template
    # for still pictures from the video model with a text encoder of its own, is the video model's image recipe
    F("minimax_h3", "MiniMax H3", r"minimax|fasth3|p[-_ ]?h3|p[-_]image|(?<![a-z])h3(?![a-z])", line="minimax", clip=("minimax",),
      marker=r"MiniMaxH3Image|PH3Image", fits={"txt2img-p": r"fl2va|p[-_ ]?h3"}),
    F("moss", "MOSS-Image", r"moss[-_ ]?image|(?<![a-z])moss(?![a-z])", clip=("moss_image",)),
    F("lens", "Lens", r"(?<![a-z])lens(?![a-z])", clip=("lens",), fits={"txt2img-turbo": r"turbo"}),
    F("boogu", "Boogu", r"boogu", clip=("boogu",)),
    F("mage_flow", "Mage-Flow", r"mage[-_ ]?flow", clip=("mage",), fits={"txt2img-turbo": r"turbo"}),
    F("ming", "Ming Image", r"ming[-_ ]?image", clip=("qwen_image",), encoder=r"ming|ling"),
    F("longcat", "LongCat", r"longcat", clip=("longcat_image",)),
    F("ovis", "Ovis", r"ovis", clip=("ovis",)),
    F("kandinsky5", "Kandinsky 5", r"kandinsky", clip=("kandinsky5_image",)),
    F("capybara", "Capybara", r"capybara", clip=("hunyuan_video_15",), marker=r"HunyuanVideo15Latent"),
    F("pixeldit", "PixelDiT", r"pixel[-_ ]?dit", clip=("pixeldit",)),
    F("omnigen2", "OmniGen2", r"omnigen", clip=("omnigen2",)),
)
FAMILIES: dict[str, Family] = {f.key: f for f in _FAMILIES}
# families ComfyShelf recognises in workflows but has no recipe for
OTHER_LABELS = {"wan": "Wan", "ltx": "LTX", "hunyuan_video": "Hunyuan Video", "other": "Other"}
OTHER_CLIP = {"wan": "wan", "ltxv": "ltx"}  # a text encoder loader's type: the family it is for
# the families with no picture recipes, told by a file's or folder's name too (smoothMixWan2214B, Wan2.1_14B_FusionX,
# wan/, ltx-2.3-22b-dev, LTX/, hunyuan_video_t2v)
OTHER_NAMES = {"wan": r"wan[-_ .]?2|wan[-_ ]?video|^wan$", "ltx": r"ltx[-_ .]?(?:v|video|\d)|^ltx$",
               "hunyuan_video": r"hunyuan[-_ ]?video|^hunyuan$"}
# families whose models come as a diffusion model alone, never a whole checkpoint: what a site calls a checkpoint of
# them goes to diffusion_models (Explore's suggested folder; a download is also told by its contents: manager.diffusion_only)
DIFFUSION_ONLY = {"wan"}


def other_match(text: str) -> str | None:
    """The family without picture recipes (Wan) a folder or file name says, if any."""
    t = text.lower()
    return next((k for k, rx in OTHER_NAMES.items() if re.search(rx, t)), None)
# when matching names: specific families before the looser ones they'd also match (SDXL's "xl" last)
MATCH_ORDER = ["auraflow", "flux2_klein9b", "flux2_klein4b", "flux3_klein", "flux2", "flux", "chroma_radiance", "chroma",
               "qwen_image2", "qwen_image", "krea2", "hidream_o1", "hidream", "minimax_h3", "zimage", "sd35"]
MATCH_ORDER += [k for k in FAMILIES if k not in MATCH_ORDER and k not in ("sd15", "sdxl")] + ["sd15", "sdxl"]


def label(family: str | None) -> str:
    f = FAMILIES.get(family or "")
    return f.label if f else OTHER_LABELS.get(family or "other", family or "Other")


@functools.lru_cache(maxsize=8192)  # the same few names, asked thousands of times while a batch is planned
def match(text: str) -> str | None:
    """The family a folder or file name says, if any."""
    t = text.lower()
    for k in MATCH_ORDER:
        if re.search(FAMILIES[k].names, t):
            return k
    return None


def refine(folder_family: str, file: str) -> str:
    """A file in a family's folder: its own name can say a more specific family of the same line
    (Flux/ flux-2-klein-9b.safetensors is Klein 9B)."""
    line = FAMILIES[folder_family].line
    by_name = match(file)
    return by_name if line and by_name and FAMILIES[by_name].line == line else folder_family


def guess(name: str | None) -> tuple[str | None, str | None]:
    """A model or LoRA file's family as its path tells it, and how: (family, "folder" or "name"), (None, None) when
    it does not. A folder that names one first (Chroma/, SDXL/, Pony/...), then the file name; then the families
    without picture recipes (Wan), by folder or name. The one guess by name: shelf.family_source adds what the user
    set and what the images say."""
    parts = (name or "").replace("\\", "/").split("/")
    for folder in parts[:-1]:
        fam = match(folder)
        if fam:
            return refine(fam, parts[-1]), "folder"
    fam = match(parts[-1])
    if fam:
        return fam, "name"
    for i, part in enumerate(parts):
        if (fam := other_match(part)):
            return fam, "folder" if i < len(parts) - 1 else "name"
    return None, None


def of_file(name: str | None) -> str | None:
    """A model or LoRA file's family as its path tells it (guess)."""
    return guess(name)[0]


def kin(family: str, file: str) -> str:
    """The line of its own a file of this family belongs to (Pony for SDXL): told by a folder, else
    the file name; "" for the family itself."""
    f = FAMILIES.get(family)
    if not f or not f.kin:
        return ""
    parts = file.replace("\\", "/").lower().split("/")
    for part in parts[:-1] + parts[-1:]:
        for name, rx in f.kin.items():
            if re.search(rx, part):
                return name
    return ""


def grouped(files: dict[str, list[str]], first: str | None = None) -> list[dict]:
    """Files by family ({family: [files]}) as groups, each family's own lines apart (SDXL, then Pony
    (SDXL)...): [{key, family, label, files}]; the first family first, known ones in their order,
    "" (no known family) last."""
    order = list(FAMILIES)
    out: dict[tuple, list] = {}
    for fam, fs in files.items():
        for f in fs:
            out.setdefault((fam, kin(fam, f)), []).append(f)
    keys = sorted(out, key=lambda k: (k[0] != first, k[0] == "", order.index(k[0]) if k[0] in order else 99, k[0], k[1]))
    return [{"key": fam + (":" + sub if sub else ""), "family": fam, "files": sorted(out[(fam, sub)], key=str.casefold),
             "label": (f"{sub} ({label(fam)})" if sub else label(fam)) if fam else "Other"} for fam, sub in keys]


def detect(loaders: list[tuple[str | None, str]], classes: set[str], model_family: str | None) -> str | None:
    """A workflow's family from its text encoder loaders ((type, file names)), its node classes and
    its model file's family. Several families share a loader type: the encoder file, a node only
    one family has and then the model's family tell them apart."""
    return _detect(tuple(loaders), frozenset(classes), model_family)


@functools.lru_cache(maxsize=4096)  # a library has few workflows, each read again for every image and job made with it
def _detect(loaders: tuple, classes: frozenset, model_family: str | None) -> str | None:
    def score(f: Family, names: str) -> int:
        s = 0
        if f.encoder:
            s += 2 if re.search(f.encoder, names, re.I) else -9
        if f.marker:
            s += 2 if any(re.search(f.marker, c) for c in classes) else -1
        return s + (f.key == model_family)

    for t, names in loaders:
        cands = [f for f in _FAMILIES if t and t in f.clip]
        if cands:
            best = max(cands, key=lambda f: score(f, names))  # ties: the first listed
            if score(best, names) <= 0 and model_family in FAMILIES:  # nothing says it: the model's family
                return model_family
            return best.key
        if t in OTHER_CLIP:
            return OTHER_CLIP[t]
    marked = [f for f in _FAMILIES if f.marker and any(re.search(f.marker, c) for c in classes)]
    if marked:
        return max(marked, key=lambda f: score(f, " ".join(n for _, n in loaders))).key
    return None


# ---------------------------------------------------------------- recipes
@functools.cache
def _index() -> dict:
    return json.loads((RECIPES / "index.json").read_text())


def recipes(family: str) -> list[str]:
    """A family's recipe names, txt2img first."""
    d = RECIPES / family
    names = sorted(p.stem for p in d.glob("*.json")) if d.is_dir() else []
    return sorted(names, key=lambda n: (n != "txt2img", n))


def recipe(family: str, name: str) -> dict:
    return copy.deepcopy(_graph(family, name))


@functools.cache
def _graph(family: str, name: str) -> dict:
    return json.loads((RECIPES / family / f"{name}.json").read_text())


def recipe_model(family: str, name: str) -> str:
    """The model file the recipe's template uses (written when you have none of its kind)."""
    return _index()["recipes"][f"{family}/{name}"]["model"]


def fitting(family: str, model: str | None, names: list[str]) -> list[str]:
    """Workflow names with the ones meant for this model file first (Flux schnell, Z-Image base...)."""
    fits = FAMILIES[family].fits if family in FAMILIES else {}
    base = (model or "").replace("\\", "/").rsplit("/", 1)[-1].lower()
    return sorted(names, key=lambda n: not (n in fits and re.search(fits[n], base)))


def native_area(family: str) -> int:
    """Pixels per image the family's main recipe makes."""
    from .anatomy import Anatomy
    names = recipes(family)
    size = Anatomy(_graph(family, names[0])).latent_size() if names else None
    return size[0] * size[1] if size and size[0] * size[1] else 1024 * 1024


# how a file's precision or format is written after its name: the same model, stored another way
_FORMS = r"fp8|fp16|bf16|fp32|fp4|nvfp4|mxfp4|e4m3fn|e5m2|scaled|mixed|fp8mixed|int8|int4|convrot|w4a8|w8a8|gptq|awq|svdq|pruned" \
    r"|f16|f32|q\d(?:_[0-9a-z])?(?:_[a-z])?|iq\d\w*|gguf"
_PRECISION = re.compile(rf"([-_.]({_FORMS}|v\d[\d.]*))+$")
_FORM = re.compile(rf"([-_.]({_FORMS}))+$", re.I)  # the same, without versions (v1, v2): a LoRA's v2 is another LoRA


def file_url(url: str | None, file: str) -> str | None:
    """The address of the file itself, which a download can fetch: a Hugging Face page of the file (/blob/) becomes
    its download (/resolve/), and a repository's page its file of that name on the main branch."""
    if not url or not url.startswith(HF + "/"):
        return url or None
    parts = url[len(HF) + 1:].split("/")
    if len(parts) > 3 and parts[2] == "blob":
        return f"{HF}/{'/'.join(parts[:2])}/resolve/{'/'.join(parts[3:])}"
    if len(parts) == 2:
        return f"{HF}/{parts[0]}/{parts[1]}/resolve/main/{file}"
    return url


def download(file: str) -> dict | None:
    """Where a recipe file comes from: {"folder", "url"}, the url one a download can fetch (file_url)."""
    base = file.replace("\\", "/").rsplit("/", 1)[-1]
    art = ARTIFACTS.get(base) or next((l.artifact for f in _FAMILIES for l in f.loras if l.artifact.file == base), None)
    if art and art.url:
        return {"folder": art.folder, "url": file_url(art.url, art.file)}
    got = _index()["files"].get(base)
    return got and {**got, "url": file_url(got.get("url"), base)}


def alike(file: str) -> str:
    """A pattern for the same file under another name: a known one, else its name without the
    precision/format suffixes (qwen_3_8b_fp8mixed -> qwen_3_8b*, a GGUF Qwen3-8B included)."""
    art = ARTIFACTS.get(file) or next((l.artifact for f in _FAMILIES for l in f.loras if l.artifact.file == file), None)
    if art:
        return art.alike
    stem = _PRECISION.sub("", Path(file).stem.lower())
    parts = re.findall(r"[a-z]+|\d+", stem)  # qwen3vl_8b ~ Qwen3-VL-8B
    return "^" + "[-_. ]?".join(parts) if len(stem) >= 4 else ""


# a model's companion for one pass of a two-pass workflow (NitroFusion2: <main>_step1, the de-distillation LoRA merged in)
COMPANION = re.compile(r"[-_]step1(?=\.\w+$)", re.I)

# Wan 2.2's two models: high noise for the first pass, low noise for the second. A pair's files have the same name but
# for that word: high_noise / low_noise, High / Low, H / L, HN / LN, Hi / Lo (each finetune names them its way).
_HIGH = re.compile(r"high[-_ ]?noise|high|hn|hi|h", re.I)
_LOW = {"highnoise": "lownoise", "high": "low", "hn": "ln", "hi": "lo", "h": "l"}


def _word_at(name: str, start: int, end: int) -> bool:
    """Whether name[start:end] is a word of its own: not inside a longer one (camelCase and digits mark edges)."""
    before, after, first = name[start - 1:start], name[end:end + 1], name[start]
    ok_before = not before.isalpha() or (first.isupper() and before.islower())
    ok_after = not after.isalpha() or (after.isupper() and not name[end - 1].isupper())
    return ok_before and ok_after


def _as_low(word: str) -> str:
    """high -> low, keeping how it was written (High -> Low, HIGH -> LOW, high_noise -> low_noise)."""
    sep = next((ch for ch in word if not ch.isalpha()), "")
    key = re.sub(r"[^a-z]", "", word.lower())
    low = _LOW[key] if not sep else "low" + sep + "noise"
    if key == "highnoise" and not sep:
        low = "low" + ("Noise" if word[4].isupper() else "noise")
    return low.upper() if word.isupper() and len(word) > 1 else low.capitalize() if word[0].isupper() else low


def video_kind(file: str | None) -> str | None:
    """What a Wan video model starts from, told by its file name: "t2v" (text), "i2v" (a picture), or None when the
    name does not say or says both (a page for both kinds, the 5B TI2V model)."""
    s = (file or "").replace("\\", "/").rsplit("/", 1)[-1].lower().replace("ti2v", "")
    kinds = {k for k in ("t2v", "i2v") if k in s}
    return kinds.pop() if len(kinds) == 1 else None


def video_kind_warning(model: str | None, workflow_model: str | None) -> str | None:
    """A warning when the model and the workflow start from different things (text, a picture)."""
    m, w = video_kind(model), video_kind(workflow_model)
    if not m or not w or m == w:
        return None
    if m == "t2v":
        return "This model makes videos from text only. This workflow starts from a picture. Pick a model with I2V in its name."
    return "This model makes videos from a picture. This workflow starts from text only. Pick a model with T2V in its name."


_LOW_WORD = re.compile(r"low[-_ ]?noise|low|ln|lo|l", re.I)


def noise_role(file: str | None) -> str | None:
    """Which of a Wan 2.2 pair a file is, by its name: "high" (the high-noise model, that lays out the motion), "low"
    (the low-noise one, that draws the detail), or None (a model on its own, or a name that does not say). The words
    a pair is told by (low_partner), as whole words; one letter (H, L) only beside a separator or digit."""
    base = (file or "").replace("\\", "/").rsplit("/", 1)[-1]
    found = set()
    for rx, role in ((_HIGH, "high"), (_LOW_WORD, "low")):
        for m in rx.finditer(base):
            w = m.group()
            if _word_at(base, m.start(), m.end()) and (len(w) > 1 or base[m.end():m.end() + 1] in "-_ .0123456789" and base[m.start() - 1:m.start()] in "-_ .0123456789"):
                found.add(role)
    return found.pop() if len(found) == 1 else None


def low_partner(high: str, have: list[str]) -> str | None:
    """A Wan 2.2 high-noise model's low-noise file, if ComfyUI has it: the same name with low for high."""
    folder, _, base = high.replace("\\", "/").rpartition("/")
    by = {f.replace("\\", "/").lower(): f for f in have}
    for m in _HIGH.finditer(base):
        if _word_at(base, m.start(), m.end()):
            want = (folder + "/" if folder else "") + base[:m.start()] + _as_low(m.group()) + base[m.end():]
            if want.lower() in by and want.lower() != high.replace("\\", "/").lower():
                return by[want.lower()]
    return None


def companion(model: str, have: list[str]) -> str | None:
    """This model's own step-1 file, if ComfyUI has it: same folder and name, plus _step1."""
    stem, dot, ext = model.rpartition(".")
    want = f"{stem}_step1.{ext}".lower() if dot else ""
    return next((f for f in have if f.replace("\\", "/").lower() == want.replace("\\", "/")), None)


# loaders: what kind of model file each loads. Diffusion model loaders are interchangeable.
CHECKPOINT, DIFFUSION = "checkpoint", "diffusion"
MODEL_LOADERS = (("CheckpointLoaderSimple", "ckpt_name", CHECKPOINT), ("UNETLoader", "unet_name", DIFFUSION),
                 ("UnetLoaderGGUF", "unet_name", DIFFUSION))


def loader_kind(class_type: str) -> str:
    return CHECKPOINT if class_type.startswith("Checkpoint") else DIFFUSION


def present(wanted: str, have: list[str]) -> bool:
    """Whether the engine has this file: at this path, or under the same name in another folder (moved into its
    family's folder since the workflow was written; the job finds it there when it is sent, shelf.resolve), or in
    another precision (version)."""
    return wanted in have or find(wanted, have, pattern="") is not None


def form_stem(file: str) -> str:
    """A file's name without folder, extension and the words of its precision or format: what its versions share
    (qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors and qwen3vl_32b_minimax_h3_int8_convrot.safetensors:
    qwen3vl_32b_minimax_h3). A remix keeps its own words (..._h3_int8_convrot_uncensored: ..._h3_uncensored)."""
    stem = Path(file.replace("\\", "/").rsplit("/", 1)[-1]).stem.lower()
    while True:  # a precision may sit before a remix's word: int8_convrot_uncensored
        bare = _FORM.sub("", stem)
        words = re.split(r"[-_.]", bare)
        inner = [w for w in words if not re.fullmatch(_FORMS, w, re.I)]
        if inner == words or not inner:
            return "_".join(inner) if inner else bare
        stem = "_".join(inner)


def form_key(file: str) -> str:
    """form_stem without its separators, to compare: Qwen3-8B-Q4_K_M.gguf and qwen_3_8b_fp8mixed are both qwen38b."""
    return re.sub(r"[-_. ]", "", form_stem(file))


def version(wanted: str, have: list[str]) -> str | None:
    """The wanted file among yours in another precision or format (int8 for nvfp4, a GGUF for safetensors): the one
    closest in name, or None. A remix (its own words) is not a version."""
    key = form_key(wanted)
    if len(key) < 4:
        return None
    cands = [f for f in have if form_key(f) == key]
    if not cands:
        return None
    import difflib
    return max(cands, key=lambda f: difflib.SequenceMatcher(None, f.lower(), wanted.lower()).ratio())


def find(wanted: str, have: list[str], pattern: str | None = None) -> str | None:
    """The wanted file among yours: the same name (in any subfolder), else one named alike (pattern; "": only the
    same file in another precision)."""
    base = lambda f: f.replace("\\", "/").rsplit("/", 1)[-1]
    same = [f for f in have if base(f).lower() == base(wanted).lower()]
    if same:
        return same[0]
    pattern = alike(wanted) if pattern is None else pattern
    if not pattern:  # the same name only, or the same file in another precision
        return version(wanted, have)
    cands = [f for f in have if re.search(pattern, base(f), re.I)]
    if not cands:
        return None
    import difflib
    return max(cands, key=lambda f: difflib.SequenceMatcher(None, base(f).lower(), wanted.lower()).ratio())
