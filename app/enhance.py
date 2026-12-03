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
import uuid
from collections import Counter
from pathlib import Path

from . import comfy, comfymeta, db, families, prefs, workflow
from .anatomy import Anatomy
from .comfymeta import CONDITIONING_FOLLOW, _is_link
from .generate import MAX_JOBS, GenError, _taken

KINDS = {"face": "Face", "textures": "Textures", "all": "All"}  # the Enhance menu's
STEPS = {"face": ["face"], "textures": ["textures"], "all": ["face", "textures"]}  # in the order they run
LABELS = {"face": "Face", "textures": "Textures", "upscale": "Upscale"}
ORDER = ["face", "textures", "upscale"]
SCALES = prefs.BY_KEY["textures_scale"].options

# Two sets of settings with the same shape: the Enhance window's (gear > Enhance) and automatic enhancement's
# (gear > Auto enhance), which starts from the same values but is never tied to it.
_PROFILES = {
    "manual": {"model": "enhance_model", "loras": "enhance_loras", "sampler": "enhance_sampler", "scheduler": "enhance_scheduler",
               "steps": "enhance_steps", "cfg": "enhance_cfg", "face_denoise": "face_denoise", "face_add": "face_add",
               "textures_denoise": "textures_denoise", "textures_add": "textures_add", "textures_scale": "textures_scale"},
    "auto": {"model": "auto_model", "loras": "auto_loras", "sampler": "auto_sampler", "scheduler": "auto_scheduler",
             "steps": "auto_steps", "cfg": "auto_cfg", "face_denoise": "auto_face_denoise", "face_add": "auto_face_add",
             "textures_denoise": "auto_textures_denoise", "textures_add": "auto_textures_add", "textures_scale": "auto_textures_scale",
             "upscale_model": "auto_upscale_model", "upscale_scale": "auto_upscale_scale"},
}


def profile(which: str = "manual") -> dict:
    """One set of settings: {model, loras, sampling, steps: {step: its defaults}}."""
    v = {k: prefs.get(key) for k, key in _PROFILES[which].items()}
    return {"model": v["model"], "loras": v["loras"],
            "sampling": {"sampler_name": v["sampler"], "scheduler": v["scheduler"], "steps": v["steps"], "cfg": v["cfg"]},
            "steps": {"face": {"denoise": v["face_denoise"], "add": v["face_add"]},
                      "textures": {"denoise": v["textures_denoise"], "add": v["textures_add"], "scale": v["textures_scale"]},
                      "upscale": {"scale": v.get("upscale_scale", 2.0), "upscaler": v.get("upscale_model", "")}}}


def defaults(step: str, which: str = "manual") -> dict:
    """A step's denoise, words added to the prompt, scale."""
    return profile(which)["steps"][step]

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
    ups = upscalers(client)  # textures and upscale: a plain resize without one
    return {"missing": [] if ups else [UPSCALER], "upscalers": ups}


def check(client: comfy.Client, kind: str | list[str]) -> dict:
    """Every step's needs (kind: a menu entry, or the steps): {missing (all steps'), steps: {step: its choices}}."""
    steps = {st: check_step(client, st) for st in (STEPS[kind] if isinstance(kind, str) else kind)}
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


def _resize(g: dict, img: list, size: tuple[int, int], scale: float, upscaler: str | None) -> tuple[list, tuple[int, int]]:
    """scale× (sides a multiple of 8): through the upscale model if one is given, then a lanczos resize to the size."""
    if scale == 1:
        return img, size
    w, h = (max(64, round(x * scale / 8) * 8) for x in size)
    if upscaler:
        m = _new(g, "UpscaleModelLoader", {"model_name": upscaler})
        img = _new(g, "ImageUpscaleWithModel", {"upscale_model": m, "image": img})
    return _new(g, "ImageScale", {"image": img, "upscale_method": "lanczos", "width": w, "height": h, "crop": "disabled"}), (w, h)


def _textures(g: dict, p: dict, img: list, sampling: dict, o: dict, size: tuple[int, int]) -> tuple[list, tuple[int, int]]:
    pos, neg = _conditioning(g, p, o.get("add", ""))
    img, size = _resize(g, img, size, float(o["scale"]), o.get("upscaler"))  # 1×: the pass alone, at the image's size
    lat = _new(g, "VAEEncode", {"pixels": img, "vae": p["vae"]})
    ks = _new(g, "KSampler", {"model": p["model"], "positive": pos, "negative": neg, "latent_image": lat, **sampling})
    return _new(g, "VAEDecode", {"samples": ks, "vae": p["vae"]}), size


def build(src: dict, kind: str | list[str], image: str, size: tuple[int, int], opts: dict, nodes: dict | None = None) -> dict:
    """The enhance job. kind: a menu entry, or the steps in order. image: its name in ComfyUI's input folder;
    size: its width and height. opts: seed (None: the image's), model (a checkpoint for the pass, with loras:
    [{name, strength}] and sampling: {sampler_name, scheduler, steps, cfg}; none: the image's own model and
    sampling), steps: {step: {denoise, add (words added to the prompt), face: detector; textures: scale,
    upscaler (None: a plain resize); upscale: scale, upscaler}}, profile: which settings fill what steps leaves
    out (manual, auto). nodes: ComfyUI's definitions of FaceDetailer (for its other inputs' defaults)."""
    order = STEPS.get(kind) if isinstance(kind, str) else kind
    if not order or any(st not in LABELS for st in order):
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
    which = opts.get("profile") or "manual"
    for step in order:
        o = {**defaults(step, which), **{k: v for k, v in ((opts.get("steps") or {}).get(step) or {}).items() if v is not None}}
        if step == "upscale":  # no sampling: the upscale model and a resize
            img, size = _resize(g, img, size, float(o["scale"]), o.get("upscaler") or None)
            continue
        sampling = {**base, "denoise": float(o["denoise"])}
        if step == "face":
            img = _face(g, p, img, sampling, o, nodes or {})
        else:
            img, size = _textures(g, p, img, sampling, o, size)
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
           "steps": [{"step": st, "label": LABELS[st], **defaults(st), **({"scales": list(SCALES)} if st == "textures" else {})} for st in STEPS[kind]],
           "model": prefs.get("enhance_model"), "models": [], "loras": prefs.get("enhance_loras"), "sampling": profile()["sampling"],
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


def _pick(choice: str | None, have: list[str], auto_first: bool = True) -> str | None:
    """A file ComfyUI has: the one asked for, '' the first (the best), '-' none."""
    if choice == "-":
        return None
    return choice if choice in have else (have[0] if have and auto_first else None)


def submit(c, ids: list[int], kind: str | list[str], req: dict, client: comfy.Client, which: str = "manual") -> dict:
    """Upload each image and queue its enhancement (kind: a menu entry, or the steps; which: the settings that
    fill what req leaves out, manual or auto). A batch uses each image's own seed; images without a workflow, or
    whose job exists or is queued already, are skipped. {sent, exists, queued, failed, reasons, error, items:
    [{id, status: sent | exists | queued | failed | not_sent, reason, prompt_id}]}"""
    order = STEPS.get(kind) if isinstance(kind, str) else kind
    if not order or any(st not in LABELS for st in order):
        raise GenError(f"unknown enhancement {kind}")
    if not ids:
        raise GenError("no images")
    if len(ids) > MAX_JOBS:
        raise GenError(f"{len(ids)} images: at most {MAX_JOBS} at once")
    have = check(client, order)
    if blocking(have["missing"]):
        raise GenError("ComfyUI lacks " + ", ".join(m["name"] for m in blocking(have["missing"])))
    prof = profile(which)
    steps = {st: {**prof["steps"][st], **{k: v for k, v in ((req.get("steps") or {}).get(st) or {}).items() if v is not None}} for st in order}
    if "face" in steps:
        f = steps["face"]
        f["detector"] = f.get("detector") if f.get("detector") in have["steps"]["face"]["detectors"] else have["steps"]["face"]["detectors"][0]
    for st in ("textures", "upscale"):
        if st in steps:
            steps[st]["upscaler"] = _pick(steps[st].get("upscaler") or "", have["steps"][st]["upscalers"])
    model = req.get("model") if req.get("model") is not None else prof["model"]
    opts = {"seed": req.get("seed") if len(ids) == 1 else None, "steps": steps, "model": model or None, "profile": which,
            "loras": prof["loras"], "sampling": prof["sampling"]}
    nodes = {"FaceDetailer": client.node("FaceDetailer")} if "face" in steps else None
    out = {"sent": 0, "exists": 0, "queued": 0, "failed": 0, "reasons": [], "error": None, "items": []}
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
            graph = build(json.loads(r["graph_json"]), order, name, (r["width"], r["height"]), opts, nodes)
        except (GenError, comfymeta.ParseError, ValueError) as e:
            out["failed"] += 1
            reasons[str(e)] += 1
            out["items"].append({"id": iid, "status": "failed", "reason": str(e), "prompt_id": None})
            continue
        sig = workflow.signature(graph)
        done, queued = _taken(c, [sig])
        if sig in done or sig in queued or sig in seen:
            st = "exists" if sig in done else "queued"
            out[st] += 1
            out["items"].append({"id": iid, "status": st, "reason": "done already" if st == "exists" else "queued already", "prompt_id": None})
            continue
        seen.add(sig)
        jobs.append((r, path, name, graph))
    out["reasons"] = [f"{n} × {why}" if n > 1 else why for why, n in reasons.most_common(4)]
    front = bool(req.get("front"))
    batch = uuid.uuid4().hex
    sent: dict[int, str] = {}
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
        seed = next((n["inputs"]["seed"] for n in graph.values() if n["class_type"] in ("FaceDetailer", "KSampler")), None)
        c.execute("INSERT INTO submissions(prompt_id, gen_sig, source_id, seed, created, kind, batch) VALUES (?,?,?,?,?,?,?)",
                  (pid, workflow.signature(graph), r["id"], seed, time.time(), "auto" if which == "auto" else "enhance", batch))
        c.commit()
        sent[r["id"]] = pid
        out["sent"] += 1
    out["items"] += [{"id": r["id"], "status": "sent", "reason": None, "prompt_id": sent[r["id"]]} if r["id"] in sent
                     else {"id": r["id"], "status": "not_sent", "reason": out["error"], "prompt_id": None} for r, *_ in jobs]
    out["not_sent"] = len(jobs) - out["sent"]
    return out
