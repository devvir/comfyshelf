"""Synthetic ComfyUI PNGs for tests and demos: API-format graphs embedded the way SaveImage does it."""
from __future__ import annotations

import json
import os
import random
import time
from pathlib import Path

from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

CHAR = "photo of a 35 year old man, short black hair, short beard, olive green bomber jacket, white t-shirt, dark blue jeans, red sneakers"


def graph(ckpt="juggernautXL_ragnarok.safetensors", loras=("dmd2_sdxl_4step_lora_fp16.safetensors",), seed=123456, steps=8,
          cfg=1.0, sampler="lcm", scheduler="sgm_uniform", scene="sitting in a cafe", negative="(ignored at CFG 1)",
          sdxl_encoder=False, advanced=False, concat=True, seed_node=False):
    """Mirrors the comic workflow: checkpoint -> LoRAs -> IPAdapter FaceID -> IPAdapter -> sampler,
    prompt -> ControlNet -> sampler."""
    g = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}}}
    model = ["1", 0]
    for i, l in enumerate(loras):
        nid = str(100 + i)
        g[nid] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model, "lora_name": l, "strength_model": 1.0}}
        model = [nid, 0]
    g["6"] = {"class_type": "IPAdapterUnifiedLoaderFaceID", "inputs": {"model": model, "preset": "FACEID PLUS V2", "lora_strength": 0.6, "provider": "CPU"}}
    g["3"] = {"class_type": "LoadImage", "inputs": {"image": "face_ref.png"}}
    g["7"] = {"class_type": "IPAdapterFaceID", "inputs": {"model": ["6", 0], "ipadapter": ["6", 1], "image": ["3", 0], "weight": 0.85, "weight_faceidv2": 1.0,
                                                          "weight_type": "linear", "combine_embeds": "concat", "start_at": 0, "end_at": 1, "embeds_scaling": "V only"}}
    g["8"] = {"class_type": "IPAdapterUnifiedLoader", "inputs": {"model": ["7", 0], "ipadapter": ["6", 1], "preset": "PLUS (high strength)"}}
    g["10"] = {"class_type": "IPAdapterAdvanced", "inputs": {"model": ["8", 0], "ipadapter": ["8", 1], "image": ["3", 0], "weight": 0.5}}
    if concat:
        g["23"] = {"class_type": "StringConcatenate", "inputs": {"string_a": CHAR, "string_b": scene, "delimiter": ", "}}
        text = ["23", 0]
    else:
        text = f"{CHAR}, {scene}"
    if sdxl_encoder:
        g["14"] = {"class_type": "CLIPTextEncodeSDXL", "inputs": {"clip": ["1", 1], "width": 1024, "height": 1024, "crop_w": 0, "crop_h": 0,
                                                                  "target_width": 1024, "target_height": 1024, "text_g": text, "text_l": text}}
    else:
        g["14"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": text}}
    g["15"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": negative}}
    g["13"] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": "xinsir-openpose-sdxl.safetensors"}}
    g["16"] = {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["14", 0], "negative": ["15", 0], "control_net": ["13", 0],
                                                                   "image": ["3", 0], "strength": 0.8, "start_percent": 0, "end_percent": 0.8, "vae": ["1", 2]}}
    g["17"] = {"class_type": "EmptyLatentImage", "inputs": {"width": 896, "height": 1152, "batch_size": 1}}
    seed_in = seed
    if seed_node:
        g["30"] = {"class_type": "PrimitiveInt", "inputs": {"value": seed}}
        seed_in = ["30", 0]
    common = {"model": ["10", 0], "positive": ["16", 0], "negative": ["16", 1], "latent_image": ["17", 0],
              "steps": steps, "cfg": cfg, "sampler_name": sampler, "scheduler": scheduler}
    if advanced:
        g["18"] = {"class_type": "KSamplerAdvanced", "inputs": common | {"noise_seed": seed_in, "add_noise": "enable", "start_at_step": 0,
                                                                         "end_at_step": 10000, "return_with_leftover_noise": "disable"}}
    else:
        g["18"] = {"class_type": "KSampler", "inputs": common | {"seed": seed_in, "denoise": 1.0}}
    g["19"] = {"class_type": "VAEDecode", "inputs": {"samples": ["18", 0], "vae": ["1", 2]}}
    g["20"] = {"class_type": "SaveImage", "inputs": {"images": ["19", 0], "filename_prefix": "ComfyUI"}}
    return g


def write_png(path: Path, g: dict | None, color=(120, 120, 120), label: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (448, 576), color)
    d = ImageDraw.Draw(im)
    d.rectangle([40, 60, 408, 516], outline=(255, 255, 255), width=6)
    d.text((56, 80), label, fill=(255, 255, 255))
    info = PngInfo()
    if g is not None:
        info.add_text("prompt", json.dumps(g))
        info.add_text("workflow", json.dumps({"nodes": [], "links": []}))
    im.save(path, pnginfo=info)
    return path


def make_demo(folder: Path, n_extra: int = 0) -> list[Path]:
    """A small realistic output folder: cfg/seed/steps sweeps over two prompts and two models."""
    rnd = random.Random(7)
    out = []
    k = 1
    scenes = ["sitting at a small table in a cozy cafe, warm window light, 35mm photo",
              "walking through an old town street, overcast light, 35mm photo"]
    palette = [(176, 112, 74), (74, 112, 150), (110, 140, 90), (150, 90, 130), (90, 90, 90)]
    for s_i, scene in enumerate(scenes):
        for ckpt in ("juggernautXL_ragnarok.safetensors", "cyberrealisticXL_v60.safetensors"):
            for cfg in (1.0, 1.3, 1.6):
                for seed in (123456, 987654):
                    g = graph(ckpt=ckpt, cfg=cfg, seed=seed, scene=scene)
                    col = tuple(min(255, c + int(cfg * 20)) for c in palette[(s_i * 2 + (ckpt[0] == "c")) % len(palette)])
                    out.append(write_png(folder / f"ComfyUI_{k:05d}_.png", g, col, f"{ckpt[:10]} cfg {cfg} seed {seed}"))
                    k += 1
    for steps in (4, 6, 8):
        g = graph(steps=steps, scene=scenes[0], sdxl_encoder=True)
        out.append(write_png(folder / "experiments" / f"ComfyUI_{k:05d}_.png", g, (60, 80, 120), f"sdxl encoder, {steps} steps"))
        k += 1
    out.append(write_png(folder / f"ComfyUI_{k:05d}_.png", graph(loras=(), scene=scenes[1], advanced=True, seed_node=True), (130, 60, 60), "no lora, KSamplerAdvanced"))
    out.append(write_png(folder / "not_from_comfy.png", None, (30, 30, 30), "no metadata"))
    for _ in range(n_extra):
        k += 1
        g = graph(cfg=rnd.choice([1.0, 1.3]), seed=rnd.randrange(10**6), scene=rnd.choice(scenes))
        out.append(write_png(folder / f"ComfyUI_{k:05d}_.png", g, palette[rnd.randrange(5)], "extra"))
    return out


if __name__ == "__main__":
    import sys
    make_demo(Path(sys.argv[1] if len(sys.argv) > 1 else "demo_images"))


def label(c, **kw):
    """Collection and tags given through the attributes route, one call per field: label(c, prompts=[h],
    collection="a/b", tags=["x"]); inherit=["tags"] puts images back on their prompt's. The last answer, once the app has reacted to the change."""
    to = {k: kw[k] for k in ("prompts", "images", "jobs") if k in kw}
    r = None
    for field in ("collection", "tags"):
        if field in kw.get("inherit", ()):
            r = c.put(f"/api/attributes/{field}/values", json={**to, "inherit": True})
        elif field in kw:
            r = c.put(f"/api/attributes/{field}/values", json={**to, "value": kw[field]})
    from app import events
    events.drain()  # what follows is done (files moved to a new collection) before the test goes on
    return r


def write_mp4(path: Path, g: dict | None, frames: int = 8, size=(64, 48), extra: dict | None = None) -> Path:
    """A short video as ComfyUI's SaveVideo writes one: its prompt and workflow in the container's metadata tags, and
    each key of the job's extra_pnginfo (extra) as a tag of its own."""
    import av
    import numpy as np
    path.parent.mkdir(parents=True, exist_ok=True)
    out = av.open(str(path), mode="w", options={"movflags": "use_metadata_tags"})
    if g is not None:
        out.metadata["prompt"] = json.dumps(g)
        out.metadata["workflow"] = json.dumps({"nodes": []})
    for k, v in (extra or {}).items():
        out.metadata[k] = json.dumps(v)
    s = out.add_stream("libx264", rate=8)
    s.codec_context.width, s.codec_context.height, s.codec_context.pix_fmt = size[0], size[1], "yuv420p"
    for i in range(frames):
        for p in s.encode(av.VideoFrame.from_ndarray(np.full((size[1], size[0], 3), 10 + i * 235 // max(1, frames - 1), np.uint8), format="rgb24")):
            out.mux(p)
    for p in s.encode():
        out.mux(p)
    out.close()
    done = time.time() - 10  # written a while ago: a video changed just now is left for the watch's next look
    os.utime(path, (done, done))
    return path
