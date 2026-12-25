"""What a job takes of a card's memory, worked out from its workflow and its model files before it has ever run. An
estimate: what a card was measured to hold while running a job with the same models replaces it (jobqueue._need).

ComfyUI does not keep everything a workflow loads on the card at once: the text encoder gives way to the diffusion
model, one of a pair (Wan's high and low noise) to the other, and the diffusion model to the VAE. So a job takes what
its largest step takes, not the sum of its files: a Wan 2.2 job names 40 GB of them and runs on a card of 24.

A diffusion step takes the model and room to work in, which ComfyUI itself reckons from the size of what it makes
(comfy/model_base.py, memory_required; notes/wan-review.md, section 7)."""
from __future__ import annotations

from pathlib import Path

GB = 2 ** 30
ALWAYS = int(0.4 * GB)  # what the driver and the engine take whatever runs
OTHER = GB              # the room a text encoder or a VAE works in (a VAE's decode is done in tiles when there is less)
TEXT, VAE = ("text_encoders", "clip"), ("vae",)
USUAL = 1024 * 1024, 832 * 480  # the pixels of a picture and of a video's frame, where the workflow takes them from a file

# family -> (ComfyUI's memory_usage_factor, picture pixels to one of the latent's, frames to one of the latent's)
WORK = {
    "sd15": (1.0, 8, 1), "sdxl": (0.8, 8, 1), "sd35": (1.6, 8, 1), "flux": (3.1, 8, 1), "chroma": (3.2, 8, 1), "lumina2": (1.4, 8, 1), "zimage": (2.8, 8, 1),
    "qwen_image": (1.8, 8, 1), "hunyuan_video": (1.8, 8, 4), "wan": (2.304, 8, 4),
}


def _number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def makes(graph: dict) -> tuple[int, int, int]:
    """What a workflow makes: the pixels of a picture or a frame, the frames (1: a picture), and how many of them the
    model works on at once (2 with a CFG over 1: with the prompt and without it)."""
    pixels, frames, twice = 0, 1, 1
    for n in graph.values():
        i = n.get("inputs") if isinstance(n, dict) else None
        if not isinstance(i, dict):
            continue
        if _number(i.get("width")) and _number(i.get("height")):
            pixels = max(pixels, int(i["width"] * i["height"]))
        elif _number(i.get("megapixels")):
            pixels = max(pixels, int(i["megapixels"] * 1024 * 1024))
        for k in ("length", "num_frames"):
            if _number(i.get(k)) and "width" in i:
                frames = max(frames, int(i[k]))
        if _number(i.get("cfg")) and i["cfg"] > 1:
            twice = 2
    return pixels or USUAL[frames > 1], frames, twice


def room_to_work(family: str | None, graph: dict) -> int:
    """The memory a diffusion step works in, beside its model. A family with no figure of its own: OTHER."""
    if family not in WORK:
        return OTHER
    factor, across, along = WORK[family]
    pixels, frames, twice = makes(graph)
    latent = pixels // across ** 2 * ((frames - 1) // along + 1) * twice
    return int(latent * 2 * 0.01 * factor * 2 ** 20)  # 2: bytes of each number


def estimate(files: dict[Path, str | None], graph: dict) -> int | None:
    """The most of a card's memory a job takes at once. files: each model file, with its family (None: a text encoder,
    a VAE, or not known)."""
    steps = []
    for f, family in files.items():
        try:
            size = f.stat().st_size
        except OSError:
            return None
        folders = {p.name for p in f.parents}
        steps.append(size + (OTHER if folders & {*TEXT, *VAE} else room_to_work(family, graph)))
    return max(steps) + ALWAYS if steps else None
