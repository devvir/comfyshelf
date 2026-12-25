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

from . import comfy, comfymeta, db, encoders, jobqueue, jobvalues, made, pipeline, prefs, traits, workflow, users
from .generate import GenError, _taken
from .graph import Graph, check as check_graph
from .states import IMG

from .enhance_steps import Step, all_steps  # noqa: E402 - one file per step

BY_ID: dict[str, Step] = {st.id: st for st in all_steps()}
ORDER = list(BY_ID)  # in the order they run
LABELS = {st.id: st.label for st in BY_ID.values()}
# the Enhance menu's entries: each step alone, and Everything (the steps that are part of it, in order)
KINDS = {**LABELS, "all": "Everything"}
STEPS = {**{i: [i] for i in BY_ID}, "all": [st.id for st in BY_ID.values() if st.in_all]}
# another model's sampling, where none is set: an ordinary checkpoint's (a distilled one wants its own: Tools > Enhance)
OTHER_MODEL = {"sampler_name": "dpmpp_2m", "scheduler": "karras", "steps": 25, "cfg": 5.0}


def profile(which: str = "manual") -> dict:
    """One set of settings (gear > Enhance, or gear > Auto enhance: the same shape, never tied to each other):
    {model, loras, sampling, steps: {step: its defaults}}."""
    p = prefs.now().enhance if which == "manual" else prefs.now().auto
    return {"model": p.model.model, "loras": [l.model_dump() for l in p.sampling.loras],
            # each one set, or none: each image's own
            "sampling": {"sampler_name": p.sampling.sampler or None, "scheduler": p.sampling.scheduler or None, "steps": p.sampling.steps, "cfg": p.sampling.cfg},
            "steps": {st.id: st.defaults(p) for st in BY_ID.values()}}


def defaults(step: str, which: str = "manual") -> dict:
    """A step's denoise, words added to the prompt, scale."""
    return profile(which)["steps"][step]


# ---------------------------------------------------------------- what ComfyUI has
def check_step(client: comfy.Client, step: str) -> dict:
    """What a step needs and ComfyUI lacks: [{name, url, where, optional?}] (optional: it works without), and its choices."""
    return BY_ID[step].check(client)


def check(client: comfy.Client, kind: str | list[str]) -> dict:
    """Every step's needs (kind: a menu entry, or the steps): {missing (all steps'), steps: {step: its choices}}."""
    steps = {st: check_step(client, st) for st in (STEPS[kind] if isinstance(kind, str) else kind)}
    if kind == "all":  # everything: a step that may be left out is not in the way when only its own files are missing
        needed = {m["name"] for st, got in steps.items() if not BY_ID[st].optional_in_all for m in got["missing"]}
        for st in (st for st in steps if BY_ID[st].optional_in_all):
            steps[st]["missing"] = [m if m["name"] in needed or m.get("optional") else m | {"optional": f"{LABELS[st]} left out meanwhile"} for m in steps[st]["missing"]]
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


def build(src: dict, kind: str | list[str], image: str | None, size: tuple[int, int], opts: dict, nodes: dict | None = None) -> dict:
    """The enhance job: the image's workflow (its loaders, LoRAs, encoders), then the steps (pipeline.py) from
    the uploaded image. kind: a menu entry, or the steps in order. image: its name in ComfyUI's input folder;
    None: the steps start from the picture the image's own workflow makes, which gives the workflow that makes the
    enhanced image in one go (made.py: what the file is described by; the job itself starts from the upload);
    size: its width and height. opts: seed (None: the image's), model (a checkpoint for the pass, with loras:
    [{name, strength}] and sampling: {sampler_name, scheduler, steps, cfg}, and its family, told by its path when not given; none: the image's own model and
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
        p = pipeline.other_model(g, src, p, opts["model"], opts.get("loras") or [], {**OTHER_MODEL, **set_}, size,
                                 opts["family"] if "family" in opts else traits.of(None, opts["model"]).family)
    elif set_:
        p = replace(p, sampling={**p.sampling, **set_})
    img = pipeline.load_image(g, image) if image is not None else made.source(g)
    if img is None:
        raise GenError("The image's workflow saves no picture.")
    which = opts.get("profile") or "manual"
    for step in order:
        o = {**defaults(step, which), **{k: v for k, v in ((opts.get("steps") or {}).get(step) or {}).items() if v is not None}}
        img, size = BY_ID[step].apply(g, p, img, size, o, nodes)
    return g.keep(pipeline.save(g, img, _prefix(src))).api()


# ---------------------------------------------------------------- the window and the job
def info(c, row, kind: str, client: comfy.Client) -> dict:
    """What the Enhance window shows: each step's defaults and choices, and what ComfyUI lacks for them."""
    if kind not in KINDS:
        raise GenError(f"unknown enhancement {kind}")
    src = json.loads(row["graph_json"])
    prof = profile()
    shown = lambda st: {"step": st, "label": LABELS[st], **prof["steps"][st], **BY_ID[st].shown()}  # noqa: E731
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
            out["upscale"] |= {k: v for k, v in check_step(client, "upscale").items() if k != "missing"}
    except comfy.ComfyError as e:
        out["comfy"] = {"ok": False, "error": str(e), "starting": e.starting, "url": client.url}
    return out


def how(kind: str | list[str], order: list[str], upscaled: bool) -> str:
    """An enhanced image's value of Enhanced (attributes/modules/core_post.py), so a way of enhancing can be
    filtered and compared: face, people, everything-upscaled, face-textures (the steps, when it was not a menu entry)."""
    what = ("everything" if kind == "all" else kind) if isinstance(kind, str) else "-".join(st for st in order if st != "upscale") or "upscale"
    return what + ("-upscaled" if upscaled or (not isinstance(kind, str) and "upscale" in order and what != "upscale") else "")


def steps_of(enhanced: str | None) -> list[str]:
    """The steps an image was enhanced with, from its Enhanced value (how()): face, everything-upscaled, face-textures."""
    if not enhanced:
        return []
    what, up = (enhanced[:-len("-upscaled")], True) if enhanced.endswith("-upscaled") else (enhanced, False)
    order = STEPS["all"] if what == "everything" else [st for st in what.split("-") if st in LABELS]
    return [st for st in ORDER if st in order or (up and st == "upscale")]


def after_generation(src: dict, order: list[str], size: tuple[int, int], client: comfy.Client) -> dict:
    """A generation's workflow (from text) with these steps after it, in one job, each with its settings from
    gear > Enhance: what New task makes when its Then enhance steps are on. GenError: a step ComfyUI lacks files or
    nodes for, or a workflow that does not make its picture from text."""
    order = [st for st in ORDER if st in order]
    if not made.from_text(src):
        raise GenError("Only a workflow that makes its picture from text can be enhanced in the same job.")
    have = check(client, order)
    if blocking(have["missing"]):
        raise GenError("ComfyUI is missing " + ", ".join(m["name"] for m in blocking(have["missing"])) + ".")
    prof = profile("manual")
    steps = {st: dict(prof["steps"][st]) for st in order}
    order = [st for st in order if BY_ID[st].choose(steps[st], have["steps"][st])]
    opts = {"seed": None, "steps": {st: steps[st] for st in order}, "model": prof["model"] or None, "profile": "manual", "loras": prof["loras"],
            "sampling": prof["sampling"]}
    nodes = {n: client.node(n) for st in order for n in BY_ID[st].nodes} or None
    return build(src, order, None, size, opts, nodes)


def needs(client: comfy.Client) -> dict[str, list[dict]]:
    """What each step lacks on this engine ({step: [{name, url, where, optional?}]}): what New task offers to add when
    the step is on."""
    return {st: check_step(client, st)["missing"] for st in ORDER}


def _asked(c, kind: str | list[str], req: dict, client: comfy.Client, which: str, one: bool) -> tuple[list[str], dict, dict | None, str]:
    """What a request asks for, with the settings that fill what it leaves out: (the steps in order, build()'s
    options, the nodes' definitions, how the result says it was enhanced)."""
    order = STEPS.get(kind) if isinstance(kind, str) else kind
    if not order or any(st not in LABELS for st in order):
        raise GenError(f"unknown enhancement {kind}")
    order = list(order)
    upscaled = bool(req.get("upscale")) and "upscale" not in order  # upscaling asked for on top of the rest
    have = check(client, kind if isinstance(kind, str) else order)
    if upscaled:
        order.append("upscale")
        have["steps"]["upscale"] = check_step(client, "upscale")
    if blocking(have["missing"]):
        raise GenError("ComfyUI is missing " + ", ".join(m["name"] for m in blocking(have["missing"])) + ".")
    prof = profile(which)
    steps = {st: {**prof["steps"][st], **{k: v for k, v in ((req.get("steps") or {}).get(st) or {}).items() if v is not None}} for st in order}
    order = [st for st in order if BY_ID[st].choose(steps[st], have["steps"][st])]  # each step's files picked; everything: without what lacks its own
    steps = {st: steps[st] for st in order}
    model = req.get("model") if req.get("model") is not None else prof["model"]
    # the sampling as the window has it (each field set, or none: each image's own); else the settings'
    sampling = {**prof["sampling"], **{k: v for k, v in (req.get("sampling") or {}).items() if k in OTHER_MODEL}}
    opts = {"seed": req.get("seed") if one else None, "steps": steps, "model": model or None, "family": traits.of(c, model).family, "profile": which,
            "loras": prof["loras"], "sampling": sampling}
    nodes = {n: client.node(n) for st in steps for n in BY_ID[st].nodes} or None
    return order, opts, nodes, how(kind, order, upscaled)


def first(c, ids: list[int], kind: str, req: dict, client: comfy.Client) -> dict | None:
    """The job of the first of these images that has a workflow, not queued: what it loads is what is asked."""
    order, opts, nodes, _how = _asked(c, kind, req, client, "manual", len(ids) == 1)
    for iid in ids[:20]:
        r = c.execute(f"SELECT * FROM images WHERE id=? AND missing != {IMG.QUEUED} AND profile = {users.profile_id()}", (iid,)).fetchone()
        if r and r["graph_json"]:
            graph = build(json.loads(r["graph_json"]), order, "x.png", (r["width"], r["height"]), opts, nodes)
            encoders.apply(c, client, graph)
            return graph
    return None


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
    order, opts, nodes, how_enhanced = _asked(c, kind, req, client, which, len(ids) == 1)
    what = KINDS.get(kind, kind) if isinstance(kind, str) else " and ".join(LABELS[st] for st in order)  # Face, Everything, Face and Textures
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
            src = json.loads(r["graph_json"])
            graph = build(src, order, name, (r["width"], r["height"]), opts, nodes)
            # an image that began as a generation from text: the workflow that makes the result in one go (made.py)
            whole = build(src, order, None, (r["width"], r["height"]), opts, nodes) if made.from_text(src) else None
            problems = check_graph(graph, client.node)
            if problems:
                raise GenError("; ".join(problems[:3]))
        except (GenError, comfymeta.ParseError, ValueError) as e:
            out["failed"] += 1
            reasons[str(e)] += 1
            out["items"].append({"id": iid, "status": "failed", "reason": str(e), "prompt_id": None})
            continue
        sig = workflow.signature(whole or graph)  # the image's own, as it will be described (made.py)
        done, queued = _taken(c, [sig])
        if sig in done or sig in queued or sig in seen:
            st = "exists" if sig in done else "queued"
            out[st] += 1
            out["items"].append({"id": iid, "status": st, "reason": "done already" if st == "exists" else "queued already", "prompt_id": None})
            continue
        seen.add(sig)
        jobs.append((r, path, name, graph, whole))
    out["reasons"] = [f"{n} × {why}" if n > 1 else why for why, n in reasons.most_common(4)]
    front = bool(req.get("front"))
    batch = uuid.uuid4().hex
    sent: dict[int, str] = {}
    # each job sent to the front goes ahead of the previous ones: send in reverse to keep the order. One write for them
    # all; each picture goes to the engine with its job (jobqueue.hand_in): queueing asks the engine nothing
    for _r, _path, _name, graph, _whole in jobs:
        encoders.apply(c, client, graph)  # the text encoders and VAEs you chose, in place of their other versions (the engine is asked for its files: never while writing)
    with jobqueue.batch(c) as breathe:
        for r, path, name, graph, whole in (reversed(jobs) if front else jobs):
            seed = next((n["inputs"]["seed"] for n in graph.values() if n["class_type"] in ("FaceDetailer", "KSampler")), None)
            # the enhanced image goes where its source is (its prompt takes the source's values where it has none), and says how it was enhanced
            from .attributes import creation
            from .attributes.modules import core_post
            given = {**creation.to_prompt(c, graph, creation.of_image(c, r["id"], users.profile_id()), users.profile_id(), fill=True), core_post.ID: how_enhanced}
            sub = (workflow.signature(whole or graph), r["id"], seed, time.time(), "auto" if which == "auto" else "enhance", batch, users.profile_id(),
                   int(bool(req.get("keep_original"))), what)
            began = (r["gen_w"] or r["width"], r["gen_h"] or r["height"])  # the size of the picture it began as: its original's
            pid = jobqueue.add(c, graph, extra=made.in_extra(whole, began), front=front, inputs=[(str(path), name)],
                               task=f"{'Auto enhance' if which == 'auto' else 'Enhance'} · {what}", also=lambda pid, sub=sub: c.execute(
                "INSERT INTO submissions(prompt_id, gen_sig, source_id, seed, created, kind, batch, profile, keep_source, what) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (pid, *sub)))
            jobvalues.give(c, pid, users.profile_id(), given, prompt_less=not creation.has_prompt(graph))
            sent[r["id"]] = pid
            out["sent"] += 1
            breathe()
    out["items"] += [{"id": r["id"], "status": "sent", "reason": None, "prompt_id": sent[r["id"]]} if r["id"] in sent
                     else {"id": r["id"], "status": "not_sent", "reason": out["error"], "prompt_id": None} for r, *_ in jobs]
    out["not_sent"] = len(jobs) - out["sent"]
    if out["sent"]:
        c.commit()
        jobqueue.queued(c)  # the worker hands them over; queueing asks the engine nothing
    return out
