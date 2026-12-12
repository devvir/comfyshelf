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

import json
import time
import uuid
from collections import Counter
from dataclasses import replace
from pathlib import Path

from . import comfy, comfymeta, db, engine_files, jobqueue, jobvalues, pipeline, prefs, workflow, users
from .generate import MAX_JOBS, GenError, _taken
from .graph import Graph, check as check_graph
from .states import IMG

KINDS = {"face": "Face", "hands": "Hands", "people": "People", "textures": "Textures", "upscale": "Upscale", "all": "Everything"}  # the Enhance menu's
STEPS = {"face": ["face"], "hands": ["hands"], "people": ["people"], "textures": ["textures"], "upscale": ["upscale"],
         "all": ["face", "hands", "people", "textures"]}  # in the order they run
LABELS = {"face": "Face", "hands": "Hands", "people": "People", "textures": "Textures", "upscale": "Upscale"}
ORDER = ["face", "hands", "people", "textures", "upscale"]
DETAIL = ("face", "hands", "people")  # found by a detector, each redrawn larger and pasted back (FaceDetailer)
SCALES = prefs.SCALES
# another model's sampling, where none is set: an ordinary checkpoint's (a distilled one wants its own: Tools > Enhance)
OTHER_MODEL = {"sampler_name": "dpmpp_2m", "scheduler": "karras", "steps": 25, "cfg": 5.0}


def profile(which: str = "manual") -> dict:
    """One set of settings (gear > Enhance, or gear > Auto enhance: the same shape, never tied to each other):
    {model, loras, sampling, steps: {step: its defaults}}."""
    p = prefs.now().enhance if which == "manual" else prefs.now().auto
    return {"model": p.model.model, "loras": [l.model_dump() for l in p.sampling.loras],
            # each one set, or none: each image's own
            "sampling": {"sampler_name": p.sampling.sampler or None, "scheduler": p.sampling.scheduler or None, "steps": p.sampling.steps, "cfg": p.sampling.cfg},
            "steps": {**{st: {"denoise": getattr(p, st).denoise, "add": getattr(p, st).add} for st in DETAIL},
                      "textures": {"denoise": p.textures.denoise, "add": p.textures.add, "scale": p.textures.scale},
                      "upscale": {"scale": p.upscale.scale, "upscaler": p.upscale.model}}}


def defaults(step: str, which: str = "manual") -> dict:
    """A step's denoise, words added to the prompt, scale."""
    return profile(which)["steps"][step]

IMPACT = {"name": "ComfyUI Impact Pack", "url": "https://github.com/ltdrdata/ComfyUI-Impact-Pack", "where": "custom_nodes"}
SUBPACK = {"name": "ComfyUI Impact Subpack", "url": "https://github.com/ltdrdata/ComfyUI-Impact-Subpack", "where": "custom_nodes"}
FACE_MODEL = {"name": "face_yolov8m.pt", "url": "https://huggingface.co/Bingsu/adetailer/resolve/main/face_yolov8m.pt",
              "where": "models/ultralytics/bbox"}
HAND_MODEL = {"name": "hand_yolov8s.pt", "url": "https://huggingface.co/Bingsu/adetailer/resolve/main/hand_yolov8s.pt",
              "where": "models/ultralytics/bbox"}
PERSON_MODEL = {"name": "person_yolov8m-seg.pt", "url": "https://huggingface.co/Bingsu/adetailer/resolve/main/person_yolov8m-seg.pt",
                "where": "models/ultralytics/segm"}
# a detail step's detector: the word its file names carry, the one to prefer, and the one to offer when there is none
DETECTOR = {"face": ("face", "bbox/face_yolov8m.pt", FACE_MODEL), "hands": ("hand", "bbox/hand_yolov8s.pt", HAND_MODEL),
            "people": ("person", "segm/person_yolov8m-seg.pt", PERSON_MODEL)}
UPSCALER = {"name": "4x-UltraSharp", "url": "https://huggingface.co/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.safetensors",
            "where": "models/upscale_models", "optional": "plain resize meanwhile"}


# ---------------------------------------------------------------- what ComfyUI has
# read fresh: you may have just installed what was missing
def detectors(client: comfy.Client, step: str = "face") -> list[str]:
    """The detectors the Subpack offers for a detail step (faces, hands, people), the usual one first."""
    word, best, _ = DETECTOR[step]
    names = [f for f in client.combo("UltralyticsDetectorProvider", "model_name", 0) if word in f.lower()]
    return sorted(names, key=lambda f: (f != best, comfymeta.natural(f)))


def upscalers(client: comfy.Client) -> list[str]:
    names = sorted(client.combo("UpscaleModelLoader", "model_name", 0), key=comfymeta.natural)
    return sorted(names, key=lambda f: "ultrasharp" not in f.lower())


def check_step(client: comfy.Client, step: str) -> dict:
    """What a step needs and ComfyUI lacks: [{name, url, where, optional?}] (optional: it works without), and its choices."""
    if step in DETAIL:
        missing = [p for p, node in ((IMPACT, "FaceDetailer"), (SUBPACK, "UltralyticsDetectorProvider")) if client.node(node, 0) is None]
        dets = detectors(client, step) if SUBPACK not in missing else []
        if not dets:
            missing.append(DETECTOR[step][2])
        return {"missing": missing, "detectors": dets}
    ups = upscalers(client)  # textures and upscale: a plain resize without one
    return {"missing": [] if ups else [UPSCALER], "upscalers": ups}


def check(client: comfy.Client, kind: str | list[str]) -> dict:
    """Every step's needs (kind: a menu entry, or the steps): {missing (all steps'), steps: {step: its choices}}."""
    steps = {st: check_step(client, st) for st in (STEPS[kind] if isinstance(kind, str) else kind)}
    if kind == "all":  # everything: what has no detector for hands or people is left out, not in the way
        for st in ("hands", "people"):
            steps[st]["missing"] = [m | {"optional": f"{LABELS[st]} left out meanwhile"} if m is DETECTOR[st][2] else m for m in steps[st]["missing"]]
    missing, seen = [], set()
    for m in (m for c in steps.values() for m in c["missing"]):
        if m["name"] not in seen:
            seen.add(m["name"])
            missing.append(m)
    return {"missing": missing, "steps": steps}


def blocking(missing: list[dict]) -> list[dict]:
    return [m for m in missing if not m.get("optional")]


# ---------------------------------------------------------------- the job's graph
def _prefix(graph: dict) -> str:
    return next((n["inputs"]["filename_prefix"] for n in graph.values()
                 if n.get("class_type") == "SaveImage" and isinstance(n.get("inputs", {}).get("filename_prefix"), str)), "ComfyUI")


def build(src: dict, kind: str | list[str], image: str, size: tuple[int, int], opts: dict, nodes: dict | None = None) -> dict:
    """The enhance job: the image's workflow (its loaders, LoRAs, encoders), then the steps (pipeline.py) from
    the uploaded image. kind: a menu entry, or the steps in order. image: its name in ComfyUI's input folder;
    size: its width and height. opts: seed (None: the image's), model (a checkpoint for the pass, with loras:
    [{name, strength}] and sampling: {sampler_name, scheduler, steps, cfg}; none: the image's own model and
    sampling), steps: {step: {denoise, add (words added to the prompt), face: detector; textures: scale,
    upscaler (None: a plain resize); upscale: scale, upscaler}}, profile: which settings fill what steps leaves
    out (manual, auto). nodes: ComfyUI's definitions of FaceDetailer (for its other inputs' defaults)."""
    order = STEPS.get(kind) if isinstance(kind, str) else kind
    if not order or any(st not in LABELS for st in order):
        raise GenError(f"unknown enhancement {kind}")
    p = pipeline.parts_of(src)
    g = Graph(src)
    if opts.get("seed") not in (None, ""):
        p = replace(p, sampling={**p.sampling, "seed": int(opts["seed"])})
    set_ = {k: v for k, v in (opts.get("sampling") or {}).items() if v not in (None, "")}  # what is set; the rest is the image's own
    if opts.get("model"):
        p = pipeline.other_model(g, src, p, opts["model"], opts.get("loras") or [], {**OTHER_MODEL, **set_}, size)
    elif set_:
        p = replace(p, sampling={**p.sampling, **set_})
    img = pipeline.load_image(g, image)
    which = opts.get("profile") or "manual"
    for step in order:
        o = {**defaults(step, which), **{k: v for k, v in ((opts.get("steps") or {}).get(step) or {}).items() if v is not None}}
        if step == "upscale":  # no sampling: the upscale model and a resize
            img, size = pipeline.resize(g, img, size, float(o["scale"]), o.get("upscaler") or None)
            continue
        sampling = {**p.sampling, "denoise": float(o["denoise"])}
        if step in DETAIL and not o.get("detector"):
            continue  # no detector for it (everything, without the hands' or people's): left out
        if step in DETAIL:
            img = pipeline.face(g, p, img, sampling, o.get("add", ""), o["detector"], (nodes or {}).get("FaceDetailer"))
        else:
            img, size = pipeline.resize(g, img, size, float(o["scale"]), o.get("upscaler"))  # 1×: the pass alone, at the image's size
            img = pipeline.img2img(g, p, img, sampling, o.get("add", ""))
    return g.keep(pipeline.save(g, img, _prefix(src))).api()


# ---------------------------------------------------------------- the window and the job
def info(c, row, kind: str, client: comfy.Client) -> dict:
    """What the Enhance window shows: each step's defaults and choices, and what ComfyUI lacks for them."""
    if kind not in KINDS:
        raise GenError(f"unknown enhancement {kind}")
    src = json.loads(row["graph_json"])
    prof = profile()
    shown = lambda st: {"step": st, "label": LABELS[st], **prof["steps"][st],  # noqa: E731
                        **({"scales": list(SCALES)} if st == "textures" else {"scales": list(prefs.UPSCALES)} if st == "upscale" else {})}
    out = {"kind": kind, "label": KINDS[kind], "image_id": row["id"], "thumb": db.media_url("thumb", row["id"], row["sha256"]),
           "size": [row["width"], row["height"]], "seed": comfymeta.parse_graph(src)["seed"],
           "steps": [shown(st) for st in STEPS[kind]],
           "upscale": None if kind == "upscale" else shown("upscale"),  # offered after any other enhancement, off unless asked for
           "model": prof["model"], "models": [], "loras": prof["loras"], "sampling": prof["sampling"], "samplers": [], "schedulers": [],
           "missing": [], "problem": None, "comfy": {"ok": True, "error": None, "url": client.url}}
    try:
        pipeline.parts_of(src)
    except (GenError, comfymeta.ParseError) as e:
        out["problem"] = str(e)
    try:
        have = check(client, kind)
        out["missing"] = have["missing"]
        o = client.options()
        out["models"], out["samplers"], out["schedulers"] = o["checkpoints"], o["samplers"], o["schedulers"]
        for st in out["steps"]:
            st |= {k: v for k, v in have["steps"][st["step"]].items() if k != "missing"}
        if out["upscale"]:
            out["upscale"]["upscalers"] = upscalers(client)
    except comfy.ComfyError as e:
        out["comfy"] = {"ok": False, "error": str(e), "starting": e.starting, "url": client.url}
    return out


def _pick(choice: str | None, have: list[str], auto_first: bool = True) -> str | None:
    """A file ComfyUI has: the one asked for, '' the first (the best), '-' none."""
    if choice == "-":
        return None
    return choice if choice in have else (have[0] if have and auto_first else None)


def tag_of(kind: str | list[str], order: list[str], upscaled: bool) -> str:
    """The tag an enhanced image gets, so a way of enhancing can be filtered and compared: enhanced-face,
    enhanced-people, enhanced-everything-upscaled, enhanced-face-textures (the steps, when it was not a menu entry)."""
    what = ("everything" if kind == "all" else kind) if isinstance(kind, str) else "-".join(st for st in order if st != "upscale") or "upscale"
    from .attributes import creation
    return f"{creation.DONE_TO}{what}" + ("-upscaled" if upscaled or (not isinstance(kind, str) and "upscale" in order and what != "upscale") else "")


def submit(c, ids: list[int], kind: str | list[str], req: dict, client: comfy.Client, which: str = "manual") -> dict:
    """Upload each image and queue its enhancement (kind: a menu entry, or the steps; which: the settings that
    fill what req leaves out, manual or auto). A batch uses each image's own seed; images without a workflow, or
    whose job exists or is queued already, are skipped. {sent, exists, queued, failed, reasons, error, items:
    [{id, status: sent | exists | queued | failed | not_sent, reason, prompt_id}]}"""
    order = STEPS.get(kind) if isinstance(kind, str) else kind
    if not order or any(st not in LABELS for st in order):
        raise GenError(f"unknown enhancement {kind}")
    if not ids:
        raise GenError("No images are selected.")
    if len(ids) > MAX_JOBS:
        raise GenError(f"At most {MAX_JOBS} images can be used at once. {len(ids)} are selected.")
    order = list(order)
    upscaled = bool(req.get("upscale")) and "upscale" not in order  # upscaling asked for on top of the rest
    have = check(client, kind if isinstance(kind, str) else order)
    if upscaled:
        order.append("upscale")
        have["steps"]["upscale"] = check_step(client, "upscale")
    if blocking(have["missing"]):
        raise GenError("ComfyUI is missing " + ", ".join(m["name"] for m in blocking(have["missing"])) + ".")
    order = [st for st in order if st not in DETAIL or have["steps"][st]["detectors"]]  # everything: without what has no detector
    prof = profile(which)
    steps = {st: {**prof["steps"][st], **{k: v for k, v in ((req.get("steps") or {}).get(st) or {}).items() if v is not None}} for st in order}
    for st in DETAIL:
        if st in steps:
            f, dets = steps[st], have["steps"][st]["detectors"]
            f["detector"] = f.get("detector") if f.get("detector") in dets else dets[0]
    for st in ("textures", "upscale"):
        if st in steps:
            steps[st]["upscaler"] = _pick(steps[st].get("upscaler") or "", have["steps"][st]["upscalers"])
    model = req.get("model") if req.get("model") is not None else prof["model"]
    # the sampling as the window has it (each field set, or none: each image's own); else the settings'
    sampling = {**prof["sampling"], **{k: v for k, v in (req.get("sampling") or {}).items() if k in OTHER_MODEL}}
    opts = {"seed": req.get("seed") if len(ids) == 1 else None, "steps": steps, "model": model or None, "profile": which,
            "loras": prof["loras"], "sampling": sampling}
    nodes = {"FaceDetailer": client.node("FaceDetailer")} if any(st in DETAIL for st in steps) else None
    tag = tag_of(kind, order, upscaled)
    out = {"sent": 0, "exists": 0, "queued": 0, "failed": 0, "reasons": [], "error": None, "items": []}
    reasons: Counter = Counter()
    jobs, seen = [], set()
    for iid in ids:
        r = c.execute(f"SELECT * FROM images WHERE id=? AND missing != {IMG.QUEUED} AND profile = {users.profile_id()}", (iid,)).fetchone()  # a queued one has no file
        try:
            if not r or not r["graph_json"]:
                raise GenError("This image has no ComfyUI workflow.")
            path = Path(r["path"])
            if not path.exists():
                raise GenError("The image file was not found. Rescan the library.")
            name = f"shelf-{r['sha256'][:16]}{path.suffix.lower() or '.png'}"  # one upload per image, whatever is done with it
            graph = build(json.loads(r["graph_json"]), order, name, (r["width"], r["height"]), opts, nodes)
            problems = check_graph(graph, client.node)
            if problems:
                raise GenError("; ".join(problems[:3]))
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
            engine_files.record(c, "input", [uploaded], users.profile_id())
            for n in graph.values():
                if n["class_type"] == "LoadImage" and n["inputs"].get("image") == name:
                    n["inputs"]["image"] = uploaded
        except comfy.ComfyError as e:
            out["error"] = str(e)
            break
        seed = next((n["inputs"]["seed"] for n in graph.values() if n["class_type"] in ("FaceDetailer", "KSampler")), None)
        # the enhanced image keeps what its source has (collection, tags, the rest), and is tagged with what was done to it
        from .attributes import creation
        given = creation.of_image(c, r["id"], users.profile_id())
        tags = [*[t for t in given.get("tags") or [] if not str(t).startswith(creation.DONE_TO)], tag]
        given = {**creation.to_prompt(c, graph, {k: v for k, v in given.items() if k != "tags"}, users.profile_id(), fill=True), "tags": tags}
        sub = (workflow.signature(graph), r["id"], seed, time.time(), "auto" if which == "auto" else "enhance", batch, users.profile_id())
        pid = jobqueue.add(c, graph, front=front, also=lambda pid, sub=sub: c.execute(
            "INSERT INTO submissions(prompt_id, gen_sig, source_id, seed, created, kind, batch, profile) VALUES (?,?,?,?,?,?,?,?)", (pid, *sub)))
        jobvalues.give(c, pid, users.profile_id(), given)
        sent[r["id"]] = pid
        out["sent"] += 1
    out["items"] += [{"id": r["id"], "status": "sent", "reason": None, "prompt_id": sent[r["id"]]} if r["id"] in sent
                     else {"id": r["id"], "status": "not_sent", "reason": out["error"], "prompt_id": None} for r, *_ in jobs]
    out["not_sent"] = len(jobs) - out["sent"]
    return out
