"""What the sources share: what a found model is, a source, and helpers (fetching, guessing a model's folder)."""
from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, field
from typing import Callable

from .. import media

TIMEOUT = 15


@dataclass
class Found:
    """A model file one can download: what to call it, where it goes (the models folder's layout), its link."""
    name: str
    filename: str
    url: str
    folder: str
    source: str = ""
    type: str = ""
    base: str = ""
    size: str = ""
    description: str = ""
    page: str = ""       # where to read about it
    downloads: int = 0   # how popular it is, as the source counts


@dataclass
class Source:
    id: str
    label: str
    search: Callable[[str, int], list[Found]]
    note: str = ""   # shown with the setting
    hosts: tuple[str, ...] = field(default_factory=tuple)  # its downloads' hosts (for tokens)
    rank: int = 50   # its place in lists and results: smallest first
    token: str = ""  # its account key in the settings (comfy.tokens.<token>), sent with searches and downloads
    default: bool = True  # searched unless the settings say otherwise
    covers: tuple[str, ...] = ()  # sources whose finds it has too: not asked when it is
    key_page: str = ""  # where an account makes its key (shown when a download asks for one)


UA = {"User-Agent": "ComfyShelf"}


def get_json(url: str, headers: dict | None = None) -> object:
    with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=TIMEOUT) as r:
        return json.loads(r.read())


MODEL_FILE = re.compile("(" + "|".join(re.escape(x) for x in media.MODEL_EXT if x != ".bin") + ")$", re.I)  # (media.py; a .bin on a model page is seldom the model)
SHARD = re.compile(r"-\d{5}-of-\d{5}\.", re.I)  # a piece of a split model: not one to download alone

# which folder of the models folder a file goes in, from words in its name, kind and tags (first match wins)
GUESS: list[tuple[str, str]] = [
    (r"\blora\b|lycoris|locon|dora", "loras"), (r"controlnet|control[-_]?net|t2i[-_]?adapter", "controlnet"),
    (r"upscal|esrgan|\b\dx[-_]|swinir|realesr", "upscale_models"), (r"\bvae\b|taesd", "vae"),
    (r"clip[-_]?vision|image[-_]?encoder", "clip_vision"), (r"ip[-_]?adapter", "ipadapter"),
    (r"t5|umt5|clip[-_]?[lg]\b|text[-_]?encoder|qwen.*vl|llava|gemma", "text_encoders"),
    (r"embedding|textual[-_]?inversion", "embeddings"), (r"\bunet\b|diffusion[-_]?model|\.gguf$|flux|wan2|hunyuan|ltx", "diffusion_models"),
]


def token(name: str) -> str:
    """An account's key from the settings (comfy.tokens.NAME); none when the settings aren't there (tests)."""
    from .. import prefs, users
    w = users.current()
    if w and not w.root:  # root's key goes with root's own browsing, and with downloads (sources.token_for): never with another user's
        return ""
    try:
        return getattr(prefs.now().comfy.tokens, name)
    except Exception:  # noqa: BLE001
        return ""


def guess_folder(*texts: str) -> str:
    t = " ".join(texts).lower()
    return next((folder for pat, folder in GUESS if re.search(pat, t)), "checkpoints")


def human(n: float) -> str:
    """A size in bytes, readably."""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return ""
