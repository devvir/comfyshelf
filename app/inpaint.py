"""Inpaint an image: its workflow made into one that draws a painted part of the image again. Unlike the other
enhancements, nothing is queued: the workflow opens on the canvas, where the mask is painted on the Load Image node
and the job is run from there.

The image's graph keeps its loaders, LoRAs, prompt encoders and sampling (seed, steps, CFG, sampler); its empty
latent and outputs make way for the image itself, loaded from ComfyUI's input folder with the mask painted on it."""
from __future__ import annotations

import json
from pathlib import Path

from . import pipeline
from .graph import Graph

DENOISE = 0.8  # how much of the masked part is drawn again: most of it, still guided by what was there
PREFIX = "inpaint"
TITLE = "Image to inpaint"


def upload_name(sha256: str, path: Path) -> str:
    """The image's name in ComfyUI's input folder: one upload per image (enhance.py uses the same)."""
    return f"shelf-{sha256[:16]}{path.suffix.lower() or '.png'}"


def graph(src: dict, image: str) -> dict:
    """The inpaint workflow (API format) for an image made by src, loaded as image from the input folder."""
    p = pipeline.parts_of(src)
    g = Graph(json.loads(json.dumps(src)))
    load = g.add("LoadImage", image=image)
    g.nodes[load.id]["_meta"] = {"title": TITLE}  # the one to paint the mask on (the workflow may load others)
    out = pipeline.inpaint(g, p, load[0], load[1], {**p.sampling, "denoise": DENOISE})
    return g.keep(pipeline.save(g, out, PREFIX)).api()
