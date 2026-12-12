"""Upscale models, for the steps that resize: read fresh from ComfyUI; a plain resize when there is none."""
from __future__ import annotations

from .. import comfymeta

UPSCALER = {"name": "4x-UltraSharp", "url": "https://huggingface.co/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.safetensors",
            "where": "models/upscale_models", "optional": "plain resize meanwhile"}


def upscalers(client) -> list[str]:
    names = sorted(client.combo("UpscaleModelLoader", "model_name", 0), key=comfymeta.natural)
    return sorted(names, key=lambda f: "ultrasharp" not in f.lower())


def check(client) -> dict:
    ups = upscalers(client)
    return {"missing": [] if ups else [UPSCALER], "upscalers": ups}


def choose(o: dict, have: dict) -> bool:
    """The upscale model asked for; '' the first (the best); '-' none (a plain resize)."""
    choice, got = o.get("upscaler") or "", have["upscalers"]
    o["upscaler"] = None if choice == "-" else choice if choice in got else (got[0] if got else None)
    return True
