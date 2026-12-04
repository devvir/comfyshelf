"""Writes tests/fixtures/object_info.json: node definitions (as ComfyUI's GET /object_info gives them) for
every node the stand-in ComfyUI (tests/fake_comfy.py) may be sent. Derived from the family recipes and the test images' workflows (inputs as
they use them, output types from what they're wired into), plus the nodes the app's own steps add (pipeline.py),
written as ComfyUI defines them. Run again when recipes change: python -m tests.make_object_info"""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BY_NAME = {"model": "MODEL", "clip": "CLIP", "vae": "VAE", "positive": "CONDITIONING", "negative": "CONDITIONING", "conditioning": "CONDITIONING",
           "conditioning_to": "CONDITIONING", "conditioning_from": "CONDITIONING", "cond1": "CONDITIONING", "cond2": "CONDITIONING",
           "cfg_conds": "CONDITIONING", "cfg_cond2_negative": "CONDITIONING", "model_negative": "MODEL",
           "latent_image": "LATENT", "samples": "LATENT", "images": "IMAGE", "image": "IMAGE", "pixels": "IMAGE", "source": "IMAGE",
           "destination": "IMAGE", "sigmas": "SIGMAS", "sampler": "SAMPLER", "guider": "GUIDER", "noise": "NOISE", "mask": "MASK",
           "control_net": "CONTROL_NET", "ipadapter": "IPADAPTER", "upscale_model": "UPSCALE_MODEL", "bbox_detector": "BBOX_DETECTOR"}
I = lambda lo=None, hi=None, d=0: ["INT", {"default": d, **({"min": lo} if lo is not None else {}), **({"max": hi} if hi is not None else {})}]  # noqa: E731
F = lambda lo=None, hi=None, d=0.0: ["FLOAT", {"default": d, **({"min": lo} if lo is not None else {}), **({"max": hi} if hi is not None else {})}]  # noqa: E731
SAMPLING = {"seed": I(0, 0xffffffffffffffff), "steps": I(1, 10000, 20), "cfg": F(0.0, 100.0, 8.0), "sampler_name": [["euler"]],
            "scheduler": [["simple"]], "denoise": F(0.0, 1.0, 1.0)}
# the nodes the app's steps add, as ComfyUI defines them (sampler and scheduler lists: tests/fake_comfy.OPTIONS)
OWN = {
    "CheckpointLoaderSimple": ({"ckpt_name": [[]]}, ["MODEL", "CLIP", "VAE"]),
    "LoraLoader": ({"model": ["MODEL"], "clip": ["CLIP"], "lora_name": [[]], "strength_model": F(-100, 100, 1), "strength_clip": F(-100, 100, 1)}, ["MODEL", "CLIP"]),
    "LoraLoaderModelOnly": ({"model": ["MODEL"], "lora_name": [[]], "strength_model": F(-100, 100, 1)}, ["MODEL"]),
    "CLIPTextEncode": ({"text": ["STRING", {"multiline": True}], "clip": ["CLIP"]}, ["CONDITIONING"]),
    "CLIPTextEncodeSDXL": ({"clip": ["CLIP"], "width": I(0, 16384, 1024), "height": I(0, 16384, 1024), "crop_w": I(0, 16384), "crop_h": I(0, 16384),
                            "target_width": I(0, 16384, 1024), "target_height": I(0, 16384, 1024), "text_g": ["STRING"], "text_l": ["STRING"]}, ["CONDITIONING"]),
    "ConditioningConcat": ({"conditioning_to": ["CONDITIONING"], "conditioning_from": ["CONDITIONING"]}, ["CONDITIONING"]),
    "ConditioningZeroOut": ({"conditioning": ["CONDITIONING"]}, ["CONDITIONING"]),
    "LoadImage": ({"image": ["STRING"]}, ["IMAGE", "MASK"]),
    "SaveImage": ({"images": ["IMAGE"], "filename_prefix": ["STRING", {"default": "ComfyUI"}]}, []),
    "VAEEncode": ({"pixels": ["IMAGE"], "vae": ["VAE"]}, ["LATENT"]),
    "VAEDecode": ({"samples": ["LATENT"], "vae": ["VAE"]}, ["IMAGE"]),
    "KSampler": ({"model": ["MODEL"], "positive": ["CONDITIONING"], "negative": ["CONDITIONING"], "latent_image": ["LATENT"], **SAMPLING}, ["LATENT"]),
    "UpscaleModelLoader": ({"model_name": [[]]}, ["UPSCALE_MODEL"]),
    "ImageUpscaleWithModel": ({"upscale_model": ["UPSCALE_MODEL"], "image": ["IMAGE"]}, ["IMAGE"]),
    "ImageScale": ({"image": ["IMAGE"], "upscale_method": [["nearest-exact", "bilinear", "area", "bicubic", "lanczos"]],
                    "width": I(0, 16384, 512), "height": I(0, 16384, 512), "crop": [["disabled", "center"]]}, ["IMAGE"]),
    "UltralyticsDetectorProvider": ({"model_name": [[]]}, ["BBOX_DETECTOR", "SEGM_DETECTOR"]),
}


def literal(v):
    return ["BOOLEAN"] if isinstance(v, bool) else ["INT", {}] if isinstance(v, int) else ["FLOAT", {}] if isinstance(v, float) else ["STRING", {}]


def main():
    from tests import samples
    graphs = [samples.graph(), samples.graph(sdxl_encoder=True), samples.graph(loras=(), advanced=True, seed_node=True)]
    for f in sorted((ROOT / "app" / "recipes").rglob("*.json")) + sorted((ROOT / "tests" / "fixtures").glob("api_*.json")):
        g = json.loads(f.read_text())
        if isinstance(g, dict) and g and all(isinstance(n, dict) and "class_type" in n for n in g.values()):
            graphs.append(g)
    outs: dict[str, dict[int, set]] = defaultdict(lambda: defaultdict(set))
    seen: dict[str, list[dict]] = defaultdict(list)
    for g in graphs:
        for n in g.values():
            seen[n["class_type"]].append(n["inputs"])
            for k, v in n["inputs"].items():
                if isinstance(v, list) and len(v) == 2 and str(v[0]) in g:
                    outs[g[str(v[0])]["class_type"]][v[1]].add(BY_NAME.get(k.split(".")[0], "*"))
    defs = {}
    for cls, inputs in seen.items():
        if cls in OWN:
            continue
        keys = {k for i in inputs for k in i}
        spec = {}
        for k in sorted(keys):
            vals = [i[k] for i in inputs if k in i]
            plain = [v for v in vals if not (isinstance(v, list) and len(v) == 2)]
            spec[k] = literal(plain[0]) if plain else [BY_NAME.get(k.split(".")[0], "*")]  # a widget may be wired too
        n_out = max(outs[cls], default=-1) + 1
        output = [next(iter(outs[cls][i])) if len(outs[cls][i]) == 1 else "*" for i in range(n_out)]
        req = {k: s for k, s in spec.items() if all(k in i for i in inputs)}
        defs[cls] = {"name": cls, "input": {"required": req, "optional": {k: s for k, s in spec.items() if k not in req}}, "output": output}
    for cls, (req, output) in OWN.items():
        defs[cls] = {"name": cls, "input": {"required": req}, "output": output}
    out = ROOT / "tests" / "fixtures" / "object_info.json"
    out.write_text(json.dumps(defs, indent=1, sort_keys=True) + "\n")
    print(f"{len(defs)} nodes -> {out}")


if __name__ == "__main__":
    main()
