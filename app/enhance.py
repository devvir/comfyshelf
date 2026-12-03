"""Enhance an image: a second, light pass over the image itself, with its own model, LoRAs and prompt.

  face      FaceDetailer (Impact Pack) finds the faces with a YOLO detector (Impact Subpack) and
            redraws each one larger, then pastes it back.
  textures  an upscale model (else a plain resize) to the new size, then a low-denoise pass over
            the whole image (built-in nodes only).
  all       every standard enhancement, one after the other in one job (face, then textures).

The image's graph keeps its loaders, LoRAs and prompt encoders (so the result files under the same
prompt); its sampler, empty latent and outputs make way for these nodes, which start from the image
uploaded to ComfyUI's input folder. Or, with an enhance model set (gear > Enhance), one checkpoint does
every image whatever made it (img2img works from the pixels): its own encoder types the same prompt,
with the sampler, steps and CFG set for it. Words added to the prompt get their own encoder,
concatenated to the prompt's conditioning, so the prompt itself stays as it was.
"""
from __future__ import annotations

import copy
import json
import time
from collections import Counter
from pathlib import Path

from . import comfy, comfymeta, db, families, prefs, workflow
from .anatomy import Anatomy
from .comfymeta import CONDITIONING_FOLLOW, _is_link
from .generate import MAX_JOBS, GenError, _taken

KINDS = {"face": "Face", "textures": "Textures", "all": "All"}
STEPS = {"face": ["face"], "textures": ["textures"], "all": ["face", "textures"]}  # in the order they run
SCALES = prefs.BY_KEY["textures_scale"].options


def defaults(step: str) -> dict:
    """A step's denoise, words added to the prompt, scale: the settings (gear > Enhance)."""
    if step == "face":
        return {"denoise": prefs.get("face_denoise"), "add": prefs.get("face_add")}
    return {"denoise": prefs.get("textures_denoise"), "add": prefs.get("textures_add"), "scale": prefs.get("textures_scale")}

IMPACT = {"name": "ComfyUI Impact Pack", "url": "https://github.com/ltdrdata/ComfyUI-Impact-Pack", "where": "custom_nodes"}
SUBPACK = {"name": "ComfyUI Impact Subpack", "url": "https://github.com/ltdrdata/ComfyUI-Impact-Subpack", "where": "custom_nodes"}
FACE_MODEL = {"name": "face_yolov8m.pt", "url": "https://huggingface.co/Bingsu/adetailer/resolve/main/face_yolov8m.pt",
              "where": "models/ultralytics/bbox"}
UPSCALER = {"name": "4x-UltraSharp", "url": "https://huggingface.co/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.safetensors",
            "where": "models/upscale_models", "optional": "plain resize meanwhile"}


# ---------------------------------------------------------------- what ComfyUI has
# read fresh: you may have just installed what was missing
def detectors(client: comfy.Client) -> list[str]:
    """Face detectors (bbox models) the Subpack offers, face_yolov8m first."""
    names = [f for f in client.combo("UltralyticsDetectorProvider", "model_name", 0) if f.startswith("bbox/") and "face" in f.lower()]
    return sorted(names, key=lambda f: (not f.endswith("/face_yolov8m.pt"), comfymeta.natural(f)))


def upscalers(client: comfy.Client) -> list[str]:
    names = sorted(client.combo("UpscaleModelLoader", "model_name", 0), key=comfymeta.natural)
    return sorted(names, key=lambda f: "ultrasharp" not in f.lower())


def check_step(client: comfy.Client, step: str) -> dict:
    """What a step needs and ComfyUI lacks: [{name, url, where, optional?}] (optional: it works without), and its choices."""
    if step == "face":
        missing = [p for p, node in ((IMPACT, "FaceDetailer"), (SUBPACK, "UltralyticsDetectorProvider")) if client.node(node, 0) is None]
        dets = detectors(client) if SUBPACK not in missing else []
        if not dets:
            missing.append(FACE_MODEL)
        return {"missing": missing, "detectors": dets}
    ups = upscalers(client)
    return {"missing": [] if ups else [UPSCALER], "upscalers": ups}


def check(client: comfy.Client, kind: str) -> dict:
    """Every step's needs: {missing (all steps'), steps: {step: its choices}}."""
    steps = {st: check_step(client, st) for st in STEPS[kind]}
    return {"missing": [m for c in steps.values() for m in c["missing"]], "steps": steps}


def blocking(missing: list[dict]) -> list[dict]:
    return [m for m in missing if not m.get("optional")]


# ---------------------------------------------------------------- the graph
def _new(g: dict, class_type: str, inputs: dict) -> list:
    nid = str(max([int(k) for k in g if str(k).isdigit()] + [0]) + 1)
    g[nid] = {"class_type": class_type, "inputs": inputs}
    return [nid, 0]


def _defaults(spec: dict, given: dict) -> dict:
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
            raise GenError(f"{spec.get('name', 'the node')} needs a {typ} input ({k}): update ComfyShelf for this version")
    return out | given


def _clip(a: Anatomy) -> list | None:
    """The text encoder (CLIP) behind the positive prompt."""
    cur, seen = a.positive_link, set()
    while _is_link(cur) and str(cur[0]) not in seen:
        seen.add(str(cur[0]))
        inp = a.nodes.get(str(cur[0]), {}).get("inputs", {})
        if _is_link(inp.get("clip")):
            return inp["clip"]
        cur = next((inp[k] for k in ("positive",) + CONDITIONING_FOLLOW if _is_link(inp.get(k))), None)
    return None


def _vae(a: Anatomy) -> list | None:
    """The VAE decoding the image (FaceDetailer, in an enhanced image, takes it itself)."""
    own = a.nodes[a.sampler]["inputs"].get("vae")
    return own if _is_link(own) else next((n["inputs"]["vae"] for n in a.nodes.values()
                                           if n["class_type"].startswith("VAEDecode") and _is_link(n["inputs"].get("vae"))), None)


def parts(graph: dict) -> dict:
    """The pieces of the image's workflow a second pass reuses."""
    a = Anatomy(graph)
    p = {"model": a.model_link, "positive": a.positive_link, "negative": a.negative_link, "clip": _clip(a), "vae": _vae(a),
         "family": a.family, "seed": a.value("seed"), "steps": a.value("steps"), "cfg": a.value("cfg"),
         "sampler": a.value("sampler"), "scheduler": a.value("scheduler")}
    for k, what in (("model", "model"), ("positive", "prompt"), ("vae", "VAE")):
        if not _is_link(p[k]):
            raise GenError(f"can't find this image's {what} in its workflow")
    return p


def sampling_prefs() -> dict:
    """How the enhance model samples (gear > Enhance)."""
    return {"sampler_name": prefs.get("enhance_sampler"), "scheduler": prefs.get("enhance_scheduler"),
            "steps": prefs.get("enhance_steps"), "cfg": prefs.get("enhance_cfg")}


def _use_model(g: dict, src: dict, p: dict, model: str, loras: list[dict], size: tuple[int, int]) -> None:
    """Another checkpoint does the pass, with its LoRAs: its model, its encoder typing the image's prompt, its VAE."""
    ck = _new(g, "CheckpointLoaderSimple", {"ckpt_name": model})[0]
    unet, clip = [ck, 0], [ck, 1]
    for lo in loras:
        lid = _new(g, "LoraLoader", {"model": unet, "clip": clip, "lora_name": lo["name"],
                                     "strength_model": lo["strength"], "strength_clip": lo["strength"]})[0]
        unet, clip = [lid, 0], [lid, 1]
    m = comfymeta.parse_graph(src)
    pg, pl = m["positive_g"], m["positive_l"]
    if pg is not None and pl and comfymeta.normalize_text(pg) != comfymeta.normalize_text(pl):  # SDXL's two prompts, kept apart
        w, h = size
        pos = _new(g, "CLIPTextEncodeSDXL", {"clip": clip, "text_g": pg, "text_l": pl, "width": w, "height": h, "crop_w": 0, "crop_h": 0,
                                             "target_width": w, "target_height": h})
    else:
        pos = _new(g, "CLIPTextEncode", {"text": m["positive"] or "", "clip": clip})
    neg = _new(g, "CLIPTextEncode", {"text": m["negative"] or "", "clip": clip})
    p.update(model=unet, clip=clip, vae=[ck, 2], positive=pos, negative=neg, family=families.of_file(model) or "sdxl")


def _prefix(graph: dict) -> str:
    return next((n["inputs"]["filename_prefix"] for n in graph.values()
                 if n.get("class_type") == "SaveImage" and isinstance(n.get("inputs", {}).get("filename_prefix"), str)), "ComfyUI")


def _prune(g: dict, keep: str) -> dict:
    """Only the nodes the output needs."""
    need, todo = set(), [keep]
    while todo:
        nid = todo.pop()
        if nid in need or nid not in g:
            continue
        need.add(nid)
        todo += [str(v[0]) for v in g[nid].get("inputs", {}).values() if _is_link(v)]
    return {k: v for k, v in g.items() if k in need}


def _conditioning(g: dict, p: dict, add: str) -> tuple[list, list]:
    """The prompt's conditioning (with words added in their own encoder) and the negative's (zeroed when it has none)."""
    pos = p["positive"]
    neg = p["negative"] if _is_link(p["negative"]) else _new(g, "ConditioningZeroOut", {"conditioning": pos})
    if add.strip():
        if not _is_link(p["clip"]):
            raise GenError("can't add words to this image's prompt")
        words = _new(g, "CLIPTextEncode", {"text": add.strip(), "clip": p["clip"]})
        pos = _new(g, "ConditioningConcat", {"conditioning_to": pos, "conditioning_from": words})
    return pos, neg


def _face(g: dict, p: dict, img: list, sampling: dict, o: dict, nodes: dict) -> list:
    if not _is_link(p["clip"]):
        raise GenError("can't find this image's text encoder in its workflow")
    pos, neg = _conditioning(g, p, o.get("add", ""))
    det = _new(g, "UltralyticsDetectorProvider", {"model_name": o["detector"]})
    side = max(512, round(families.native_area(p["family"]) ** 0.5 / 8) * 8) if p["family"] in families.FAMILIES else 1024
    spec = nodes.get("FaceDetailer") or {"input": {"required": {}}}
    inputs = _defaults(spec, {"image": img, "model": p["model"], "clip": p["clip"], "vae": p["vae"], "positive": pos, "negative": neg,
                              "bbox_detector": det, "guide_size": side, **sampling})
    inputs["max_size"] = max(inputs.get("max_size") or 0, side)
    return _new(g, "FaceDetailer", inputs)


def _textures(g: dict, p: dict, img: list, sampling: dict, o: dict, size: tuple[int, int]) -> list:
    pos, neg = _conditioning(g, p, o.get("add", ""))
    scale = float(o.get("scale") or defaults("textures")["scale"])
    if scale != 1:  # 1×: the pass alone, at the image's size
        w, h = (max(64, round(x * scale / 8) * 8) for x in size)
        if o.get("upscaler"):
            m = _new(g, "UpscaleModelLoader", {"model_name": o["upscaler"]})
            img = _new(g, "ImageUpscaleWithModel", {"upscale_model": m, "image": img})
        img = _new(g, "ImageScale", {"image": img, "upscale_method": "lanczos", "width": w, "height": h, "crop": "disabled"})
    lat = _new(g, "VAEEncode", {"pixels": img, "vae": p["vae"]})
    ks = _new(g, "KSampler", {"model": p["model"], "positive": pos, "negative": neg, "latent_image": lat, **sampling})
    return _new(g, "VAEDecode", {"samples": ks, "vae": p["vae"]})


def build(src: dict, kind: str, image: str, size: tuple[int, int], opts: dict, nodes: dict | None = None) -> dict:
    """The enhance job. image: its name in ComfyUI's input folder; size: its width and height.
    opts: seed (None: the image's), model (a checkpoint for the pass, with loras: [{name, strength}] and
    sampling: {sampler_name, scheduler, steps, cfg}; none: the image's own model and sampling), steps: {step: {denoise, add (words added to the
    prompt), face: detector; textures: scale, upscaler (None: a plain resize)}}. nodes: ComfyUI's definitions
    of FaceDetailer (for its other inputs' defaults)."""
    if kind not in STEPS:
        raise GenError(f"unknown enhancement {kind}")
    p = parts(src)
    g = copy.deepcopy(src)
    num = lambda v, d, t: t(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else d
    base = {"seed": int(opts["seed"]) if opts.get("seed") not in (None, "") else num(p["seed"], 0, int),
            "steps": num(p["steps"], 20, int), "cfg": num(p["cfg"], 1.0, float),
            "sampler_name": p["sampler"] if isinstance(p["sampler"], str) else "euler",
            "scheduler": p["scheduler"] if isinstance(p["scheduler"], str) else "simple"}
    if opts.get("model"):
        _use_model(g, src, p, opts["model"], opts.get("loras") or [], size)
        base |= opts["sampling"]
    img = _new(g, "LoadImage", {"image": image})
    for step in STEPS[kind]:
        o = {**defaults(step), **{k: v for k, v in ((opts.get("steps") or {}).get(step) or {}).items() if v is not None}}
        sampling = {**base, "denoise": float(o["denoise"])}
        img = _face(g, p, img, sampling, o, nodes or {}) if step == "face" else _textures(g, p, img, sampling, o, size)
    save = _new(g, "SaveImage", {"images": img, "filename_prefix": _prefix(src)})
    return _prune(g, save[0])


# ---------------------------------------------------------------- the window and the job
def info(c, row, kind: str, client: comfy.Client) -> dict:
    """What the Enhance window shows: each step's defaults and choices, and what ComfyUI lacks for them."""
    if kind not in KINDS:
        raise GenError(f"unknown enhancement {kind}")
    src = json.loads(row["graph_json"])
    out = {"kind": kind, "label": KINDS[kind], "image_id": row["id"], "thumb": db.media_url("thumb", row["id"], row["sha256"]),
           "size": [row["width"], row["height"]], "seed": comfymeta.parse_graph(src)["seed"],
           "steps": [{"step": st, "label": KINDS[st], **defaults(st), **({"scales": list(SCALES)} if st == "textures" else {})} for st in STEPS[kind]],
           "model": prefs.get("enhance_model"), "models": [], "loras": prefs.get("enhance_loras"), "sampling": sampling_prefs(),
           "missing": [], "problem": None, "comfy": {"ok": True, "error": None, "url": client.url}}
    try:
        parts(src)
    except (GenError, comfymeta.ParseError) as e:
        out["problem"] = str(e)
    try:
        have = check(client, kind)
        out["missing"] = have["missing"]
        out["models"] = client.options()["checkpoints"]
        for st in out["steps"]:
            st |= {k: v for k, v in have["steps"][st["step"]].items() if k != "missing"}
    except comfy.ComfyError as e:
        out["comfy"] = {"ok": False, "error": str(e), "url": client.url}
    return out


def submit(c, ids: list[int], kind: str, req: dict, client: comfy.Client) -> dict:
    """Upload each image and queue its enhancement. A batch uses each image's own seed; images without a
    workflow, or whose job exists or is queued already, are skipped. {sent, exists, queued, failed, reasons, error}"""
    if kind not in KINDS:
        raise GenError(f"unknown enhancement {kind}")
    if not ids:
        raise GenError("no images")
    if len(ids) > MAX_JOBS:
        raise GenError(f"{len(ids)} images: at most {MAX_JOBS} at once")
    have = check(client, kind)
    if blocking(have["missing"]):
        raise GenError("ComfyUI lacks " + ", ".join(m["name"] for m in blocking(have["missing"])))
    steps = {st: dict((req.get("steps") or {}).get(st) or {}) for st in STEPS[kind]}
    if "face" in steps:
        f = steps["face"]
        f["detector"] = f.get("detector") if f.get("detector") in have["steps"]["face"]["detectors"] else have["steps"]["face"]["detectors"][0]
    if "textures" in steps:
        t, ups = steps["textures"], have["steps"]["textures"]["upscalers"]
        t["upscaler"] = t.get("upscaler") if t.get("upscaler") in ups else (ups or [None])[0]
    model = req.get("model") if req.get("model") is not None else prefs.get("enhance_model")
    opts = {"seed": req.get("seed") if len(ids) == 1 else None, "steps": steps, "model": model or None,
            "loras": prefs.get("enhance_loras"), "sampling": sampling_prefs()}
    nodes = {"FaceDetailer": client.node("FaceDetailer")} if "face" in steps else None
    out = {"sent": 0, "exists": 0, "queued": 0, "failed": 0, "reasons": [], "error": None}
    reasons: Counter = Counter()
    jobs, seen = [], set()
    for iid in ids:
        r = c.execute("SELECT * FROM images WHERE id=?", (iid,)).fetchone()
        try:
            if not r or not r["graph_json"]:
                raise GenError("no ComfyUI workflow")
            path = Path(r["path"])
            if not path.exists():
                raise GenError("file gone (run a scan)")
            name = f"shelf-{r['sha256'][:16]}{path.suffix.lower() or '.png'}"  # one upload per image, whatever is done with it
            graph = build(json.loads(r["graph_json"]), kind, name, (r["width"], r["height"]), opts, nodes)
        except (GenError, comfymeta.ParseError, ValueError) as e:
            out["failed"] += 1
            reasons[str(e)] += 1
            continue
        sig = workflow.signature(graph)
        done, queued = _taken(c, [sig])
        if sig in done or sig in queued or sig in seen:
            out["exists" if sig in done else "queued"] += 1
            continue
        seen.add(sig)
        jobs.append((r, path, name, graph))
    out["reasons"] = [f"{n} × {why}" if n > 1 else why for why, n in reasons.most_common(4)]
    front = bool(req.get("front"))
    # each job sent to the front goes ahead of the previous ones: send in reverse to keep the order
    for r, path, name, graph in (reversed(jobs) if front else jobs):
        try:
            uploaded = client.upload_image(path, name)
            for n in graph.values():
                if n["class_type"] == "LoadImage" and n["inputs"].get("image") == name:
                    n["inputs"]["image"] = uploaded
            pid = client.queue_prompt(graph, front=front)
        except comfy.ComfyError as e:
            out["error"] = str(e)
            break
        seed = next(n["inputs"]["seed"] for n in graph.values() if n["class_type"] in ("FaceDetailer", "KSampler"))
        c.execute("INSERT INTO submissions(prompt_id, gen_sig, source_id, seed, created) VALUES (?,?,?,?,?)",
                  (pid, workflow.signature(graph), r["id"], seed, time.time()))
        c.commit()
        out["sent"] += 1
    out["not_sent"] = len(jobs) - out["sent"]
    return out
