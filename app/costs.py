"""What a model file costs before it is used: how much of a card's memory it takes, and how much of the machine's.
Two files of the same model can differ by tens of gigabytes: a file in a quantized layout (ComfyUI's scaled fp8,
GGUF) is read through the system's cache, any other is copied into each engine's memory (ram.py says how that was
found). A file here says which it is in its header; one listed at a site, only in its name."""
from __future__ import annotations

import re
from pathlib import Path

from . import families, ram
from . import card as card_

ROOM = card_.OTHER + card_.ALWAYS  # what runs on the card beside the file, at the least
BESIDE = ram.IDLE + ram.WORK       # what an engine holds beside its files
FOLDERS = ("checkpoints", "diffusion_models", "unet", "text_encoders", "clip")  # the files large enough to matter
_QUANTIZED = re.compile(r"\.gguf$|scaled|int8|int4|nf4|svdq|nvfp4", re.I)  # the layouts read through the cache, as files are named


def is_text(path: Path) -> bool:
    return any(p.name in ram.TEXT for p in path.parents)


def card(path: Path) -> int:
    return path.stat().st_size


def ram_of(path: Path) -> int:
    """What an engine copies of this file into its own memory (a text encoder always: it leaves the card for it)."""
    return path.stat().st_size if is_text(path) or not ram.mapped(path) else 0


def listed(name: str, folder: str, size: int) -> int:
    """The same for a file listed at a site, told by its name and the folder it would go to."""
    return size if folder.split("/")[0] in ram.TEXT or not _QUANTIZED.search(name) else 0


def versions(file: str, have) -> list[str]:
    """The same model among these files, in another precision or format."""
    key = families.form_key(file)
    return [f for f in have if f != file and families.form_key(f) == key] if len(key) >= 4 else []


def lighter(name: str, files: list[dict]) -> str | None:
    """The version of a listed file, listed beside it, that costs this machine least trouble: the largest that is not
    marked heavy (a larger file is closer to the original)."""
    near = versions(name, [f["name"] for f in files if not f.get("heavy")])
    return max((f for f in files if f["name"] in near), key=lambda f: f["size"], default={}).get("name")
