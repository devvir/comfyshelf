"""New ComfyUI jobs from an indexed image: settings changes, seed lists, and skipping duplicates.

A job is a duplicate when its graph signature (workflow.signature) matches
  - an indexed image, or
  - a job sent earlier that is still queued, or finished less than DONE_GRACE seconds ago
    (its image may not be scanned yet).
"""
from __future__ import annotations

import json
import random
import re
import time
import uuid

from . import comfy, comfymeta, db, families, jobqueue, jobvalues, workflow, users
from . import graph as graph_mod
from . import shelf as shelf_mod
from .anatomy import Anatomy
from .attributes import creation
from .shelf import Shelf
from .states import IMG, JOB

MAX_JOBS = 1000
DONE_GRACE = 30 * 60
SEED_MAX = 2**50


class GenError(Exception):
    pass


# ---------------------------------------------------------------- template
def template_row(c, image_id: int | None = None, prompt: str | None = None):
    """The image to start from: the given one, or the newest image of a prompt / alias group."""
    if image_id is not None:
        r = c.execute(f"SELECT * FROM images WHERE id=? AND graph_json IS NOT NULL AND missing != {IMG.QUEUED} AND profile = {users.profile_id()}", (image_id,)).fetchone()
    elif prompt:
        if prompt.startswith("alias:"):
            from . import labels
            r = c.execute(f"""SELECT * FROM images WHERE missing = {IMG.PRESENT} AND has_meta=1 AND graph_json IS NOT NULL AND profile=? AND prompt_hash IN
                             ({labels.named()} AND v.value = ?) ORDER BY made_at DESC LIMIT 1""", (users.profile_id(), users.profile_id(), prompt[6:])).fetchone()
        else:
            r = c.execute(f"""SELECT * FROM images WHERE missing = {IMG.PRESENT} AND has_meta=1 AND graph_json IS NOT NULL AND profile=? AND prompt_hash=?
                             ORDER BY made_at DESC LIMIT 1""", (users.profile_id(), prompt)).fetchone()
    else:
        r = None
    if not r:
        raise GenError("No image with a ComfyUI workflow was found.")
    return r


def _plain(file: str) -> str:
    """A model file as the pickers show it: without its extension (detail.safetensors is "detail")."""
    return re.sub(r"\.(safetensors|ckpt|pt|pth|bin|gguf|sft)$", "", file, flags=re.I)


def task_row(c, prompt_id: str) -> dict:
    """A queued job (waiting, running or finished) as a template, like an image row."""
    graph = jobqueue.graph_of(c, prompt_id)
    if not graph:
        raise GenError("That job is no longer in the queue.")
    return {"id": None, "prompt_id": prompt_id, "graph_json": json.dumps(graph)}


def blank_row(client: comfy.Client) -> dict:
    """A task from nothing (a prompt brought from elsewhere): a plain text-to-image workflow with the first
    checkpoint the engine has. "model" is what to start with when the engine has no checkpoint, only other models."""
    try:
        files = shelf_mod.model_files(client)
    except comfy.ComfyError:
        files = {}
    ckpt = next((f for f, (cls, _, _) in files.items() if cls == "CheckpointLoaderSimple"), "")
    graph = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
             "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["1", 1]}},
             "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["1", 1]}},
             "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
             "5": {"class_type": "KSampler", "inputs": {"seed": 1, "steps": 25, "cfg": 6.0, "sampler_name": "euler", "scheduler": "normal", "denoise": 1.0,
                                                        "model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0]}},
             "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
             "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": "ComfyShelf"}}}
    return {"id": None, "prompt_id": None, "graph_json": json.dumps(graph), "model": None if ckpt else next(iter(files), None)}


# ---------------------------------------------------------------- the task's workflow
OWN = "own"  # the workflow name for "this image's workflow"
SETTINGS = [("sampler", "Sampler", "select"), ("scheduler", "Scheduler", "select"), ("cfg", "CFG", "float"),
            ("guidance", "Guidance", "float"), ("steps", "Steps", "int"), ("shift", "Shift", "float")]


def _words(a: Anatomy, role: str) -> dict:
    """A workflow's prompt as {"text"} or {"g", "l"} ({} when it has none): all of it, a fixed part joined before
    the typed words included (a character, a system prompt)."""
    link = a.positive_link if role == "positive" else a.negative_link
    return a.g.text_for(link, role) or {}


def _gl(a: Anatomy, role: str = "positive") -> bool:
    """Two prompts to type (SDXL's G and L), each in its own place. G and L taken from the same text are one prompt."""
    slots = a.text.get(role) or {}
    return "g" in slots and slots["g"] != slots["l"]


def _typed(a: Anatomy, role: str) -> dict:
    """The words typed where this workflow takes them (Anatomy.text), without a fixed part joined before them:
    what editing the prompt replaces: {"text"}, or {"g", "l"} when they are typed apart. {} when it has no place."""
    slots = a.text.get(role) or {}
    val = lambda s: str(a.nodes[s.node]["inputs"][s.key] or "")  # noqa: E731
    if "g" in slots and not _gl(a, role):
        return {"text": val(slots["g"])}
    return {k: val(s) for k, s in slots.items()}


def _native_size(family: str, w: int, h: int) -> tuple[int, int]:
    """The same aspect at the family's native area, in steps of 16."""
    area = families.native_area(family) if family in families.FAMILIES else 1024 * 1024
    k = (area / max(1, w * h)) ** 0.5
    return max(16, round(w * k / 16) * 16), max(16, round(h * k / 16) * 16)


FILE = "file:"  # a workflow opened from ComfyUI's workflows folder: "file:<path in it>"


def choose(c, row, client: comfy.Client, shelf: Shelf | None, model: str | None = None, name: str | None = None,
           prefer_shelf: bool = False) -> dict:
    """The model, family and workflow of a task: the named one (also an opened file), else the image's
    own workflow for a model of its family (unless prefer_shelf), else that family's first shelf
    workflow that can load the model. {model, loader, family, workflows, name, graph, own, missing,
    problem, warning}"""
    src = json.loads(row["graph_json"])
    sa = Anatomy(src)
    files = shelf_mod.model_files(client)
    mods = shelf_mod.models(c, client)
    fam_of = {f: k for k, fs in mods.items() for f in fs}
    model = model or sa.model_file
    family = fam_of.get(model) or sa.family
    if family not in families.FAMILIES and family != sa.family:
        family = sa.family  # a model of no known family: it can only go into the image's own workflow
    kind = files[model][2] if model in files else None
    if shelf and shelf.root:
        shelf_mod.ensure(c, client, shelf, family)
    flows = [{"name": w["name"], "graph": w["graph"], "error": w["error"]} for w in (shelf_mod.workflows(client, shelf, family) if shelf else [])]
    order = families.fitting(family, model, [w["name"] for w in flows])  # Flux schnell's, Z-Image base's... first
    flows.sort(key=lambda w: order.index(w["name"]))
    if family == sa.family:
        flows.insert(0, {"name": OWN, "graph": src, "error": None})
    warning = None
    if name and name.startswith(FILE) and shelf and shelf.root and users.is_root():  # opened by you (root's own folder): it must be for this family
        w = shelf_mod.open_file(shelf, name[len(FILE):])
        if w["graph"]:
            wf = Anatomy(w["graph"]).family
            if wf in families.FAMILIES and wf != family:
                w["error"] = f"This workflow is for {families.label(wf)}. The model is {families.label(family)}."
            elif wf not in families.FAMILIES:
                warning = f"ComfyShelf could not tell which family this workflow is for. Check that the workflow is for {families.label(family)}."
        flows.append({"name": name, "graph": w["graph"], "error": w["error"]})
    for w in flows:  # a workflow loads either all-in-one checkpoints or diffusion models
        wk = Anatomy(w["graph"]).loader_kind if w["graph"] else None
        if not w["error"] and kind and wk and wk != kind:
            w["error"] = f"for {shelf_mod.KIND_LABEL[wk]}"
    usable = [w for w in flows if not w["error"]]
    if prefer_shelf and len(usable) > 1 and usable[0]["name"] == OWN:
        usable = usable[1:] + usable[:1]
    pick = next((w for w in flows if w["name"] == name), None) or (usable[0] if usable else None) or (flows[0] if flows else None)
    out = {"model": model, "loader": files[model][0] if model in files else None, "family": family,
           "workflows": [{"name": w["name"], "error": w["error"]} for w in flows],
           "name": pick["name"] if pick else None, "graph": pick["graph"] if pick else None, "own": bool(pick and pick["name"] == OWN),
           "missing": [], "problem": None, "warning": warning}
    if not pick:
        out["problem"] = f"no {families.label(family)} workflow" + ("" if shelf and shelf.root else ": set COMFYUI_DIR")
    elif pick["error"]:
        out["problem"] = f"{pick['name'].removeprefix(FILE)}: {pick['error']}"
    elif not out["own"]:
        if model and Anatomy(pick["graph"]).loader:
            out["graph"] = _companions(pick["graph"], Anatomy(pick["graph"]), model, client)
        out["missing"] = shelf_mod.missing(client, out["graph"])
    return out


def _loras(a: Anatomy) -> list[dict]:
    """The workflow's LoRAs as the window lists them."""
    return [{"name": l["name"], "strength": l["strength"], "clip": l["clip"]} for l in workflow.loras_of(a)]


def _lora_offer(c, client: comfy.Client, family: str, a: Anatomy) -> dict:
    """What can be added: every LoRA the engine has, the family's own speed and quality LoRAs (with your file for
    each, None when it is not downloaded) and whether a LoRA can also change the text encoder in this workflow."""
    fam = families.FAMILIES.get(family)
    return {"lora_names": client.options()["loras"],
            "lora_suggested": [{"label": l.label, "file": shelf_mod.lora_file(c, client, l), "strength": l.strength} for l in (fam.loras if fam else ())],
            "lora_clip": bool(a.loader and workflow.clip_beside(a.g, a.loader.node))}


def _same_loras(want: list[dict], have: list[dict]) -> bool:
    """The same LoRAs at the same strengths, in any order: the order they are listed in changes no job (set_loras
    keeps those kept where they are)."""
    if len(want) != len(have) or {w["name"] for w in want} != {h["name"] for h in have}:
        return False
    by = {h["name"]: h for h in have}
    return all(float(w.get("strength", 1.0)) == by[w["name"]]["strength"]
               and (w.get("clip") is None or by[w["name"]]["clip"] is None or float(w["clip"]) == by[w["name"]]["clip"]) for w in want)


def template_info(c, row, client: comfy.Client, shelf: Shelf | None = None, model: str | None = None, workflow: str | None = None,
                  prefer_shelf: bool = False) -> dict:
    """What the New task window shows: models by family, the workflows for the chosen model's family,
    the prompt (editable), size, the settings that workflow has, its optional LoRAs, and the seed."""
    src = json.loads(row["graph_json"])
    sa, sm = Anatomy(src), comfymeta.parse_graph(src)
    try:
        opts, err, starting = client.options(), None, False
        ch = choose(c, row, client, shelf, model, workflow, prefer_shelf)
        mods = shelf_mod.models(c, client)
    except comfy.ComfyError as e:
        opts, err, starting, mods = None, str(e), e.starting, {}
        ch = {"model": sa.model_file, "family": sa.family, "workflows": [{"name": OWN, "error": None}], "name": OWN, "graph": src,
              "own": True, "missing": [], "problem": None}
    g = ch["graph"] or src
    a = Anatomy(g)
    choices = {"sampler": (opts or {}).get("samplers", []), "scheduler": (opts or {}).get("schedulers", [])}
    # the image's own workflow: the words as typed there (editing replaces those; a fixed part before them stays);
    # another workflow: all of the image's prompt
    pos = _typed(a, "positive") if ch["own"] else _words(sa, "positive")
    neg_typed = _typed(a, "negative") if ch["own"] else {}
    w, h = sa.latent_size() or ((row["width"], row["height"]) if row["id"] and row["width"] else (1024, 1024))
    size = (w, h) if ch["family"] == sa.family else _native_size(ch["family"], w, h)
    # models: families that have a workflow recipe or files, the image's family first; "" = can't tell
    # each model as you name it: its alias, else its file name without folder or extension (A-Z by that)
    al = db.aliases(c)
    shown = lambda f: al.get(("model", comfymeta.strip_ext(f))) or comfymeta.strip_ext(f)
    groups = [g | {"files": sorted(({"file": f, "label": shown(f)} for f in g["files"]), key=lambda x: comfymeta.natural(x["label"]))}
              for g in families.grouped(mods, first=sa.family)]
    return {
        "image_id": row["id"], "thumb": db.media_url("thumb", row["id"], row["sha256"]) if row["id"] else None,
        "task_id": row["prompt_id"] if isinstance(row, dict) else None,
        "attributes": creation.inherited(c, row, users.profile_id()),  # what its new images take from it
        "source_family": sa.family, "family": ch["family"], "family_label": families.label(ch["family"]),
        "model": ch["model"], "models": groups,
        "workflow": ch["name"], "workflows": ch["workflows"], "missing": ch["missing"], "problem": ch["problem"], "warning": ch.get("warning"),
        "prompt": {"kind": "gl" if _gl(a) else "text",
                   "editable": bool(a.text["positive"]), "negative_used": bool(a.text["negative"]),
                   "positive": pos["text"] if "text" in pos else sm["positive"], "g": pos.get("g", pos.get("text", "")), "l": pos.get("l", pos.get("text", "")),
                   "negative": neg_typed.get("text", neg_typed.get("g")) if neg_typed else (sm["negative"] or ""), "hash": sm["prompt_hash"]},
        "size": list(size), "resizable": a.size is not None,
        "settings": [{"key": k, "label": lbl, "type": t, "value": a.value(k), **({"options": choices[k]} if t == "select" else {})}
                     for k, lbl, t in SETTINGS if k in a.free],
        "loras": _loras(a),
        **(_lora_offer(c, client, ch["family"], a) if opts is not None else {"lora_names": [], "lora_suggested": [], "lora_clip": False}),
        "seed": sm["seed"], "seedable": "seed" in a.slots,
        "comfy": {"ok": opts is not None, "error": err, "starting": starting, "url": client.url},
    }


# ---------------------------------------------------------------- seeds
def parse_seed_spec(spec: str) -> list[int]:
    """'1-100, 250, 300-305' -> seeds, in order, without repeats."""
    out, seen = [], set()
    for part in re.split(r"[,\s]+", spec.strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not m:
            raise GenError(f'"{part}" is not a seed. Use numbers and ranges such as 1-100, 250.')
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        if b < a:
            a, b = b, a
        if b - a + 1 + len(out) > MAX_JOBS * 10:
            raise GenError(f"At most {MAX_JOBS} jobs can be queued at once.")
        for s in range(a, b + 1):
            if s not in seen:
                seen.add(s)
                out.append(s)
    return out


def _taken(c, sigs: list[str]) -> tuple[set[str], set[str]]:
    """Which signatures already exist as images, and which are queued or recently done."""
    have, queued = set(), set()
    for i in range(0, len(sigs), 500):
        chunk = sigs[i:i + 500]
        q = ",".join("?" * len(chunk))
        have |= {r[0] for r in c.execute(f"SELECT gen_sig FROM images WHERE missing = {IMG.PRESENT} AND profile=? AND gen_sig IN ({q})", [users.profile_id(), *chunk])}  # made in this space
        queued |= {r[0] for r in c.execute(f"""SELECT s.gen_sig FROM submissions s JOIN queue j ON j.id = s.prompt_id
                   WHERE j.profile = ? AND s.gen_sig IN ({q})
                   AND (s.status='queued' OR (s.status='done' AND s.created > ?))""", [users.profile_id(), *chunk, time.time() - DONE_GRACE])}  # in this space's queue
    return have, queued


def _companions(graph: dict, a: Anatomy, model: str, client: comfy.Client) -> dict:
    """The other passes of a two-pass workflow load the chosen model's own step-1 file when there is one."""
    out = None
    for nid, n in graph.items():
        f = n.get("inputs", {}).get("unet_name")
        if nid == a.loader.node or not isinstance(f, str) or not families.COMPANION.search(f):
            continue
        mine = families.companion(model, client.combo(n["class_type"], "unet_name"))
        if mine and mine != f:
            out = out or json.loads(json.dumps(graph))
            out[nid]["inputs"]["unet_name"] = mine
    return out or graph


def plan(c, row, req: dict, client: comfy.Client | None = None, shelf: Shelf | None = None, seen: set | None = None) -> dict:
    """Work out the jobs for a request; nothing is sent.

    req: model, workflow ("own" or a shelf workflow's name), prompt {positive | g, l, negative}, size [w, h],
         settings {cfg, steps, ...}, loras [{name, strength, clip}] (None: as the workflow has them), seed_mode ('same' | 'list' | 'random'),
         seed_spec (for 'list'), count (for 'random').
    seen: the jobs (signatures) a batch's other images already counted: one that would make the same job is not
    counted again, whether it would be new, made already or queued."""
    src = json.loads(row["graph_json"])
    meta = comfymeta.parse_graph(src)
    if client is None:  # tests and old callers: the image's own workflow
        ch = {"family": Anatomy(src).family, "graph": src, "own": True, "missing": [], "problem": None, "name": OWN}
    else:
        ch = choose(c, row, client, shelf, req.get("model"), req.get("workflow"))
    if ch["problem"]:
        raise GenError(ch["problem"])
    if ch["missing"]:
        raise GenError(f"The workflow {families.label(ch['family'])}/{ch['name']} needs files that ComfyUI does not have: "
                       + ", ".join(_plain(m["file"]) for m in ch["missing"]) + ". The Workflows tool has the download links.")
    graph = ch["graph"]
    a = Anatomy(graph)
    edits: dict = {}
    sets = {k: v for k, v in (req.get("settings") or {}).items() if k in a.free and v not in (None, "") and v != a.value(k)}
    if sets:
        edits["settings"] = sets
    if req.get("model") and a.loader and req["model"] != a.model_file:
        edits["model"] = req["model"]
        edits["model_loader"] = ch.get("loader")
    p = req.get("prompt")
    if p and a.text["positive"]:  # only what differs from the workflow, so an untouched prompt changes nothing
        pos = {"g": p.get("g", ""), "l": p.get("l", "")} if _gl(a) else {"text": p.get("positive", p.get("g", ""))}
        typed_neg = _typed(a, "negative")
        cur_neg = typed_neg.get("text", typed_neg.get("g", ""))
        neg = p.get("negative", "") if a.text["negative"] else None
        if pos != _typed(a, "positive") or (neg is not None and neg != cur_neg):
            edits["prompt"] = {"positive": pos}
            if neg is not None:
                edits["prompt"]["negative"] = {"g": neg, "l": neg} if "g" in a.text["negative"] else {"text": neg}
    elif p and not ch["own"]:
        raise GenError("The prompt of this workflow cannot be changed.")
    if req.get("size") and a.size:
        w, h = (int(x) for x in req["size"])
        if (w, h) != (a.value_of(a.size["width"]), a.value_of(a.size["height"])):
            edits["size"] = (w, h)
    if req.get("loras") is not None:
        have = workflow.loras_of(a)
        want = [dict(w) for w in req["loras"] if w.get("name")]
        if req.get("loras_mode") == "add":  # a batch: these on top of each image's own (one it has already: at this strength)
            want = [h for h in have if h["name"] not in {w["name"] for w in want}] + want
        if not _same_loras(want, have):
            new = [w["name"] for w in want if w["name"] not in {h["name"] for h in have}]
            gone = [n for n in new if client is not None and n not in client.options()["loras"]]
            if gone:
                raise GenError("ComfyUI does not have " + ("this LoRA: " if len(gone) == 1 else "these LoRAs: ") + ", ".join(map(_plain, gone)) + ".")
            edits["loras"] = want
    if "seed" not in a.slots:  # no seed to change (DisableNoise...): one job
        req = {**req, "seed_mode": "same"}
    try:
        workflow.build(graph, seed=0 if "seed" in a.slots else None, **edits)  # fail early on an impossible edit
    except ValueError as e:
        raise GenError(str(e)) from None

    mode = req.get("seed_mode", "list")
    count = max(1, min(int(req.get("count") or 1), MAX_JOBS))
    send, exist, queued = [], [], []

    seedable = "seed" in a.slots

    def check(seeds: list[int]) -> None:
        if seedable and len(seeds) > 1:  # worked out once; the others differ by their seed alone
            built = workflow.build(graph, seed=seeds[0], **edits)
            jobs, sigs = list(zip(seeds, workflow.reseeded(built, seeds))), workflow.signatures(built, seeds)
        else:
            jobs = [(s, workflow.build(graph, seed=s if seedable else None, **edits)) for s in seeds]
            sigs = [workflow.signature(g) for _, g in jobs]
        have, q = _taken(c, sigs)
        batch_seen = {j["sig"] for j in send}
        for (s, g), sig in zip(jobs, sigs):
            if seen is not None:
                if sig in seen:
                    continue
                seen.add(sig)
            if sig in have:
                exist.append(s)
            elif sig in q:
                queued.append(s)
            elif sig not in batch_seen:
                send.append({"seed": s, "graph": g, "sig": sig})
                batch_seen.add(sig)

    if mode == "same":
        check([meta["seed"] or 0])
    elif mode == "list":
        seeds = parse_seed_spec(req.get("seed_spec") or "")
        if not seeds:
            raise GenError("Enter at least one seed.")
        if len(seeds) > MAX_JOBS * 10:
            raise GenError(f"At most {MAX_JOBS} jobs can be queued at once.")
        check(seeds)
        if len(send) > MAX_JOBS:
            raise GenError(f"At most {MAX_JOBS} jobs can be queued at once. This would queue {len(send)}.")
    elif mode in ("next", "random"):
        rnd = random.Random()
        nxt = (meta["seed"] or 0) + 1
        tried = 0
        while len(send) < count and tried < count * 50:
            need = count - len(send)
            if mode == "next":
                seeds = list(range(nxt, nxt + need))
                nxt += need
            else:
                seeds = [rnd.randrange(SEED_MAX) for _ in range(need)]
            tried += need
            check(seeds)
        send = send[:count]
    else:
        raise GenError(f"unknown seed mode {mode}")
    if send and client:  # what ComfyUI would refuse, said now (the jobs differ only in their seed)
        try:
            problems = graph_mod.check(send[0]["graph"], client.node)
        except comfy.ComfyError:
            problems = []  # ComfyUI unreachable: it says so when the jobs are sent
        if problems:
            raise GenError("; ".join(problems[:3]))
    return {"send": send, "exist": exist, "queued": queued, "edits": sorted(edits)}


def prompt_hash_of(graph: dict) -> str | None:
    """A workflow's prompt's hash; None when it has none we can name."""
    try:
        return comfymeta.parse_graph(graph).get("prompt_hash")
    except Exception:  # noqa: BLE001 - not a workflow we understand
        return None


def prompt_now(c, row, graph: dict) -> dict | None:
    """An edited prompt that is another prompt already, with values of its own: those values (the attributes set on
    the prompt) and how many images it has, so New task can say what queueing would change. None otherwise."""
    h = prompt_hash_of(graph)
    keys = row.keys() if row is not None else ()
    src = row["prompt_hash"] if "prompt_hash" in keys else (prompt_hash_of(json.loads(row["graph_json"])) if "graph_json" in keys and row["graph_json"] else None)
    P = users.profile_id()
    if not h or h == src or not c.execute("SELECT 1 FROM prompts WHERE profile = ? AND hash = ?", (P, h)).fetchone():
        return None
    from .attributes import storage
    vals = {}
    for a in creation.creatable():
        got = storage.prompt_values(c, a.id, P, h)
        if got:
            vals[a.id] = got if a.many else got[0]
    if not vals:
        return None
    n = c.execute(f"SELECT COUNT(*) FROM images WHERE profile = ? AND prompt_hash = ? AND missing != {IMG.MISSING}", (P, h)).fetchone()[0]
    return {"attrs": vals, "images": n}


class Chosen:
    """What New task set for the attributes: the values given, and those set to none (not taken from the source)."""

    def __init__(self, attributes: dict | None):
        self.given = creation.clean(attributes or {})
        self.cleared = tuple(k for k, v in (attributes or {}).items() if v in (None, "", []))
        self._done: set[str] = set()  # the prompts given them already: each once, however many of its jobs are sent

    def to(self, c, graph: dict) -> dict:
        """Given to the job's prompt (in place of what it had); what stays with the job."""
        h = prompt_hash_of(graph)
        if h in self._done:
            on_prompt = {a.id for a in creation.carried() if a.on_prompt}
            return {k: v for k, v in self.given.items() if k not in on_prompt}
        if h:
            self._done.add(h)
        return creation.to_prompt(c, graph, self.given, users.profile_id(), cleared=self.cleared)


def _own(c, row, graph: dict, chosen: Chosen) -> dict:
    """A new job's prompt is given its values, and what is left is the job's own (returned). First its source's,
    where the prompt has none (the source an image, done or not, or a queued job): its images go where the source
    is. Then what New task set, over whatever the prompt had."""
    set_here = {*chosen.given, *chosen.cleared}  # not taken from the source: New task's word on them stands
    source = {k: v for k, v in creation.inherited(c, row, users.profile_id()).items() if k not in set_here}
    takes = creation.to_prompt(c, graph, source, users.profile_id(), fill=True)
    if not set_here:
        return takes
    return {**takes, **dict.fromkeys(chosen.cleared), **chosen.to(c, graph)}


def _send(c, plans: list[tuple[dict, list[dict]]], client: comfy.Client, front: bool, attributes: dict | None = None) -> tuple[int, list[str], str | None]:
    """Queue each source's jobs (row, its jobs), as one batch (automatic enhancement ranks within it) and one change
    to the queue: each at the end, or at the front (sent in reverse there, so they keep their order). Then the
    engine is handed the next job at once; if it refuses it (a model it lacks, a bad value), that is the error, and
    the job shows as failed in the Queue. (queued, prompt ids, error)"""
    ids, batch, chosen, profile = [], uuid.uuid4().hex, Chosen(attributes), users.profile_id()
    with jobqueue.batch(c):
        # a source's jobs differ by their seed alone: one prompt, given its values once, before any of the jobs
        # exists (each is handed over with its prompt's values); what is left is each job's own
        jobs = [(row, job, own) for row, js in plans if js for own in [_own(c, row, js[0]["graph"], chosen)] for job in js]
        for row, job, own in (reversed(jobs) if front else jobs):
            pid = jobqueue.add(c, job["graph"], front=front, also=lambda pid, row=row, job=job: c.execute(
                "INSERT INTO submissions(prompt_id, gen_sig, source_id, seed, created, kind, batch, profile) VALUES (?,?,?,?,?,'task',?,?)",
                (pid, job["sig"], row["id"], job["seed"], time.time(), batch, profile)))
            ids.append((pid, own))
        for pid, own in ids:
            jobvalues.give(c, pid, profile, own)
    ids = [pid for pid, _ in ids]
    c.commit()  # the jobs are in the queue whatever the engine does next
    jobqueue.tick_soon(client)  # handed over now, without this request waiting on a busy engine
    failed = c.execute(f"SELECT error FROM queue WHERE state = '{JOB.FAILED}' AND id IN (%s)" % ",".join("?" * len(ids)), ids).fetchone() if ids else None
    return len(ids), ids, failed[0] if failed else None


def submit(c, row, req: dict, client: comfy.Client, shelf: Shelf | None = None) -> dict:
    """Queue what a request asks for. req["attributes"]: what New task set for the attributes (Chosen)."""
    p = plan(c, row, req, client, shelf)
    sent, ids, error = _send(c, [(row, p["send"])], client, bool(req.get("front")), req.get("attributes"))
    return {"sent": sent, "skipped_existing": len(p["exist"]), "skipped_queued": len(p["queued"]),
            "not_sent": len(p["send"]) - sent, "prompt_ids": ids, "error": error}


# ---------------------------------------------------------------- many images at once
def joined(a: str, b: str) -> str:
    """Two pieces of a prompt as one: a comma between them, unless one is already there."""
    a, b = (a or "").strip(), (b or "").strip()
    if not a or not b:
        return a or b
    return f"{a} {b}" if a.endswith(",") or b.startswith(",") else f"{a}, {b}"


PROMPT_FIELDS = ("positive", "g", "l", "negative")


def _batch_prompt(p: dict, given: dict | None, add: dict | None) -> dict:
    """An image's own prompt with what a batch sets for all (given: a field's whole text) and adds to all (add: text
    before and after a field's own). A field named for the other shape counts for this one: positive for G and L,
    G for positive."""
    own = {"g": p["g"], "l": p["l"]} if p["kind"] == "gl" else {"positive": p["positive"]}
    own["negative"] = p["negative"]
    alias = {"g": ("g", "positive"), "l": ("l", "positive"), "positive": ("positive", "g"), "negative": ("negative",)}
    for field in own:
        for name in alias[field]:
            if given and given.get(name) is not None:
                own[field] = given[name]
                break
        for name in alias[field]:
            extra = (add or {}).get(name)
            if extra:
                own[field] = joined(joined(extra.get("before", ""), own[field]), extra.get("after", ""))
                break
    return own


def batch_req(c, row, req: dict, client: comfy.Client, shelf: Shelf | None) -> dict:
    """One image's request in a batch: the same as opening that image alone and changing what the batch changed.
    Each keeps its own prompt and size (at a new family's native area when the model's family differs) and, unless
    set for all, its model, settings and LoRAs. req's prompt sets a field for all; prompt_add adds text before or
    after each one's own (prepend, append); size sets it for all."""
    t = template_info(c, row, client, shelf, req.get("model") or None, req.get("workflow") or None,
                      prefer_shelf=bool(req.get("model")) and req.get("workflow") != OWN)
    if t["comfy"]["error"]:
        raise comfy.ComfyError(t["comfy"]["error"])
    p = t["prompt"]
    prompt = _batch_prompt(p, req.get("prompt"), req.get("prompt_add")) if p["editable"] else None
    if not p["editable"] and (any(v is not None for v in (req.get("prompt") or {}).values()) or req.get("prompt_add")):
        raise GenError("The prompt of this workflow cannot be changed.")
    size = (req.get("size") or t["size"]) if t["resizable"] else None
    has = {s["key"] for s in t["settings"]}
    return {"model": t["model"], "workflow": t["workflow"], "prompt": prompt, "size": size,
            "settings": {k: v for k, v in (req.get("settings") or {}).items() if k in has and v not in (None, "")},
            "loras": req.get("loras"), "loras_mode": req.get("loras_mode"),
            "seed_mode": req.get("seed_mode", "same"), "seed_spec": req.get("seed_spec", ""), "count": req.get("count", 1)}


def _batch_rows(c, req: dict, client: comfy.Client):
    """The batch's images (image_ids) or ComfyUI jobs (task_ids), each as a row, or the reason it can't be one."""
    for pid in req.get("task_ids") or []:
        try:
            yield task_row(c, pid)
        except GenError as e:
            yield e
    for iid in req.get("image_ids") or []:
        r = c.execute(f"SELECT * FROM images WHERE id=? AND missing != {IMG.QUEUED} AND profile = {users.profile_id()}", (iid,)).fetchone()  # a queued one: its job is the source
        yield r if r and r["graph_json"] else GenError("This image has no ComfyUI workflow.")


def plan_many(c, req: dict, client: comfy.Client, shelf: Shelf | None) -> dict:
    """Each image's (or job's) plan; the ones that can't be done are counted with their reasons. {plans: [(row, plan)], ...}"""
    n = len(req.get("image_ids") or []) + len(req.get("task_ids") or [])
    if not n:
        raise GenError("No images are selected.")
    if n > MAX_JOBS:
        raise GenError(f"At most {MAX_JOBS} images can be used at once. {n} are selected.")
    plans, reasons, seen = [], {}, set()  # seen: jobs counted once, however many images would make them
    for r in _batch_rows(c, req, client):
        try:
            if isinstance(r, GenError):
                raise r
            plans.append((r, plan(c, r, batch_req(c, r, req, client, shelf), client, shelf, seen)))
        except (GenError, comfymeta.ParseError, ValueError) as e:
            reasons[str(e)] = reasons.get(str(e), 0) + 1
    send = sum(len(p["send"]) for _, p in plans)
    if send > MAX_JOBS:
        raise GenError(f"At most {MAX_JOBS} jobs can be queued at once. This would queue {send}.")
    return {"plans": plans, "send": send, "exist": sum(len(p["exist"]) for _, p in plans), "queued": sum(len(p["queued"]) for _, p in plans),
            "failed": sum(reasons.values()), "reasons": [f"{n} × {why}" if n > 1 else why for why, n in sorted(reasons.items(), key=lambda x: -x[1])[:4]]}


def common(c, req: dict, client: comfy.Client, shelf: Shelf | None) -> dict:
    """What a batch's images have in common, for its window: each field's value when every image has the same,
    else None (it varies). With a model (and workflow) for all, as they would be with it."""
    rows = [r for r in _batch_rows(c, req, client) if not isinstance(r, GenError)]
    if not rows:
        raise GenError("No images are selected.")
    vals: dict[str, list] = {}
    keys: dict[str, set] = {"settings": set()}
    creatable_ids = [a.id for a in creation.creatable()]
    for r in rows[:MAX_JOBS]:
        try:
            t = template_info(c, r, client, shelf, req.get("model") or None, req.get("workflow") or None,
                              prefer_shelf=bool(req.get("model")) and req.get("workflow") != OWN)
        except (GenError, comfymeta.ParseError, ValueError):
            continue
        p = t["prompt"]
        one = {"model": t["model"], "seed": t.get("seed"), "size": list(t["size"]) if t["resizable"] else None,
               "positive": p["positive"] if p["editable"] and p["kind"] != "gl" else (p["g"] if p["editable"] and p["g"] == p["l"] else None),
               "g": p["g"] if p["editable"] else None, "l": p["l"] if p["editable"] else None,
               "negative": p["negative"] if p["editable"] else None}
        for k, v in one.items():
            vals.setdefault(k, []).append(v)
        for a in creatable_ids:
            vals.setdefault("attr:" + a, []).append(t["attributes"].get(a))
        for s in t["settings"]:
            vals.setdefault("set:" + s["key"], []).append(s["value"])
            keys["settings"].add(s["key"])
        vals.setdefault("loras", []).append(t["loras"])
    n = len(vals.get("model", []))
    if not n:
        raise GenError("None of these images can be generated again.")

    def same(k: str):
        v = vals.get(k, [])
        return v[0] if len(v) == n and all(x == v[0] for x in v) else None
    return {"images": n, "model": same("model"), "seed": same("seed"), "size": same("size"),
            "prompt": {k: same(k) for k in PROMPT_FIELDS},
            "settings": {k: same("set:" + k) for k in sorted(keys["settings"])},
            "loras": same("loras"),  # the list when every image has the same one
            # the values each new image takes from its own: what all have (left out where none has one), None where they differ
            "attributes": {a: same("attr:" + a) for a in creatable_ids if any(v is not None for v in vals.get("attr:" + a, []))}}


def submit_many(c, req: dict, client: comfy.Client, shelf: Shelf | None) -> dict:
    p = plan_many(c, req, client, shelf)
    sent, pids, error = _send(c, [(row, pl["send"]) for row, pl in p["plans"]], client, bool(req.get("front")), req.get("attributes"))
    return {"sent": sent, "skipped_existing": p["exist"], "skipped_queued": p["queued"], "not_sent": p["send"] - sent,
            "prompt_ids": pids, "error": error, "failed": p["failed"], "reasons": p["reasons"]}


_seen_done = 0


def refresh(c) -> dict:
    """The queue's sizes, as its worker left them (background/queue.py); finished_now: how many jobs ended well
    since the last look (their images are there to index). How each job ended is written when it ends (jobqueue)."""
    global _seen_done
    finished, _seen_done = jobqueue.done_count - _seen_done, jobqueue.done_count
    runs = jobqueue.running_jobs(c)
    run = runs[0] if runs else None
    ours = c.execute("SELECT COUNT(*) FROM submissions WHERE status='queued'").fetchone()[0]
    failed = c.execute(f"SELECT COUNT(*) FROM queue WHERE state = '{JOB.FAILED}' AND finished_at > ?", (time.time() - 86400,)).fetchone()[0]
    return {"running": len(runs), "pending": jobqueue.count_waiting(c), "running_id": run["id"] if run else None, "running_ids": [r["id"] for r in runs],
            "ours": ours, "finished_now": finished, "failed_24h": failed}
