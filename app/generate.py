"""New ComfyUI jobs from an indexed image: settings changes, seed lists, and skipping duplicates.

A job is a duplicate when its graph signature (workflow.signature) matches
  - an indexed image, in the library or in the trash, or
  - a job sent earlier that is still queued, or finished less than DONE_GRACE seconds ago
    (its image may not be scanned yet).

Working out a batch's jobs costs each image its own share only: what the engine and the shelf offer is read once
for the request (Offer), and the library and the queue are looked at once for all the jobs (taken). Nothing waits
on the engine but its model lists, and those only before it first gave them (comfy.Client.known).
"""
from __future__ import annotations

import copy
import functools
import json
import random
import re
import threading
import time
import uuid
from collections import Counter
from concurrent.futures import Future

from pathlib import Path

from . import archive, canvas, comfy, comfymeta, converting, db, encoders, families, jobqueue, jobvalues, loading, media, prompt_parts, nodes_needed, workflow, users
from . import made as made_mod
from . import graph as graph_mod
from . import shelf as shelf_mod
from .anatomy import Anatomy, text_key
from .attributes import creation
from .shelf import Shelf
from .states import IMG, JOB, sql_in

MAX_JOBS = 1000     # automatic enhancement queues its images in parts of this many (auto.py)
MAX_SEEDS = 10_000  # seeds for one image: a guard against a slip (1-1000000), not a limit of the queue
DONE_GRACE = 30 * 60
SEED_MAX = 2**50  # the ceiling of random seeds, as ComfyUI's page randomizes, within what every engine accepts


class GenError(Exception):
    pass


# ---------------------------------------------------------------- template
def template_row(c, image_id: int | None = None, prompt: str | None = None, any_file: bool = False):
    """The image to start from: the given one, or the newest image of a prompt / alias group. any_file: a file with no
    workflow too (New task with a template)."""
    if image_id is not None:
        r = c.execute(f"SELECT * FROM images WHERE id=? AND missing != {IMG.QUEUED} AND profile = {users.profile_id()}", (image_id,)).fetchone()
        if r and not r["graph_json"] and not any_file:
            r = None
        if r and not r["graph_json"]:  # a photograph, a file made elsewhere: a template can work on it, with words of its own
            return {**dict(r), "graph_json": json.dumps(_plain_graph("")), NO_WORKFLOW: True}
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
        raise GenError("No image or video with a ComfyUI workflow was found.")
    return r


NO_WORKFLOW = "no_workflow"  # a source row's mark: its file carries no workflow (the plain one stands in for its settings)


def _plain(file: str) -> str:
    """A model file as the pickers show it: without its extension (detail.safetensors is "detail")."""
    return re.sub(r"\.(safetensors|ckpt|pt|pth|bin|gguf|sft)$", "", file, flags=re.I)


def task_row(c, prompt_id: str) -> dict:
    """A queued job (waiting, running or finished) as a template, like an image row."""
    graph = jobqueue.graph_of(c, prompt_id)
    if not graph:
        raise GenError("That job is no longer in the queue.")
    return {"id": None, "prompt_id": prompt_id, "graph_json": json.dumps(graph)}


def _plain_graph(ckpt: str) -> dict:
    """A plain text-to-image workflow with this checkpoint and no words."""
    return {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
            "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["1", 1]}},
            "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["1", 1]}},
            "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
            "5": {"class_type": "KSampler", "inputs": {"seed": 1, "steps": 25, "cfg": 6.0, "sampler_name": "euler", "scheduler": "normal", "denoise": 1.0,
                                                       "model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0]}},
            "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
            "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": "ComfyShelf"}}}


def blank_row(client: comfy.Client) -> dict:
    """A task from nothing (a prompt brought from elsewhere): a plain text-to-image workflow with the first
    checkpoint the engine has. "model" is what to start with when the engine has no checkpoint, only other models."""
    try:
        files = shelf_mod.model_files(client)
    except comfy.ComfyError:
        files = {}
    ckpt = next((f for f, (cls, _, _) in files.items() if cls == "CheckpointLoaderSimple"), "")
    return {"id": None, "prompt_id": None, "graph_json": json.dumps(_plain_graph(ckpt)), "model": None if ckpt else next(iter(files), None)}


# ---------------------------------------------------------------- the task's workflow
OWN = "own"  # the workflow name for "this image's workflow"


def is_own(name: str | None) -> bool:
    return name == OWN
SETTINGS = [("sampler", "Sampler", "select"), ("scheduler", "Scheduler", "select"), ("cfg", "CFG", "float"),
            ("guidance", "Guidance", "float"), ("steps", "Steps", "int"), ("shift", "Shift", "float")]
PASS_SETTINGS = [("steps", "Steps", "int", None), ("switch", "Second pass from step", "int", None)]  # a split schedule's whole


def file_choices(client: comfy.Client | None, loader: str, key: str, current: str | None) -> list[str]:
    """What a text encoder or VAE setting offers: the workflow's own file, and the engine's files that are the same in
    another precision or a remix of it (qwen3vl_32b_minimax_h3: its int8, NVFP4 and uncensored ones), A-Z. Never a
    file of another kind: a Wan VAE is not offered for MiniMax H3."""
    have = client.combo(loader, key) if client is not None else []
    base = families.form_key(current or "")
    fit = [f for f in have if len(base) >= 4 and families.form_key(f).startswith(base)]
    return sorted({*fit, *([current] if current else [])}, key=comfymeta.natural)


def _settings(a: Anatomy) -> list[dict]:
    """The settings a task may change: each one the workflow has; in a split schedule, the whole's, then each pass's;
    then the words of each prompt but the main one (a second pass's, a video's later parts), by prompt."""
    if len(a.passes) < 2:
        out = [{"key": k, "label": lbl, "type": t, "value": a.value(k)} for k, lbl, t in SETTINGS if k in a.free]
    else:
        out = [{"key": k, "label": lbl, "type": t, "value": a.value(k)} for k, lbl, t, _ in PASS_SETTINGS if k in a.free]
        for i in range(1, len(a.passes) + 1):
            out += [{"key": f"{k}@{i}", "label": lbl, "type": t, "value": a.value(f"{k}@{i}"), "of_pass": i}
                    for k, lbl, t in SETTINGS if f"{k}@{i}" in a.free]
    if "seconds" in a.free:  # a video's length: whole seconds where the template counts them so
        s = a.slots["seconds"]
        out.append({"key": "seconds", "label": "Seconds", "type": "int" if a.nodes[s.node]["class_type"] == "PrimitiveInt" else "float",
                    "value": a.value("seconds")})
    for k in a.files:  # the text encoders and the VAE: their choices are the files that fit (file_choices)
        n = k.rsplit("_", 1)[-1]
        label = "VAE" if k == "vae" else "Text encoder" + (f" {n}" if n.isdigit() else "")
        out.append({"key": k, "label": label, "type": "select", "value": a.value(k)})
    for ps in a.prompts[1:]:
        for role, name in (("positive", "Prompt"), ("negative", "Negative")):
            for part, sl in (ps[role] or {}).items():
                k = text_key(sl, part)
                if k in a.free and all(x["key"] != k for x in out):  # one place, one field (shared by two prompts: the first's)
                    out.append({"key": k, "label": f"{name} {part.upper()}" if part in ("g", "l") else name, "type": "text",
                                "value": str(a.value(k) or ""), "prompt": ps["label"], "role": role})
    return out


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
LISTS = (*dict.fromkeys(cls for cls, _, _ in families.MODEL_LOADERS), shelf_mod.LORA_LIST[0])  # the engine's lists a job is worked out from (Client.known)


class Source:
    """An image or job a new task starts from, read once: its workflow, what the workflow is made of, what it says."""

    def __init__(self, row):
        self.row = row
        self.graph = json.loads(row["graph_json"])

    @functools.cached_property
    def generation(self) -> dict | None:
        """An enhanced image's generation alone (None for any other): its workflow (graph) makes it in one go, the
        generation and then each enhancement (made.py), and New task starts a new image from the generation, at the
        size typed in the window. The workflow of the first original before it is that generation (its artifact)."""
        keys = self.row.keys() if hasattr(self.row, "keys") else ()
        job = self.row["job"] if "job" in keys else None
        if not job or not self.row["id"]:
            return None
        for r in db.connect().execute("SELECT graph_json FROM artifacts WHERE job = ? AND kind = 'original' AND graph_json IS NOT NULL ORDER BY ord, id", (job,)):
            try:
                g = json.loads(r[0])
            except ValueError:
                continue
            if made_mod.from_text(g) and g != self.graph:
                return g
        return None

    @functools.cached_property
    def anatomy(self) -> Anatomy:
        return Anatomy(self.graph)

    @functools.cached_property
    def meta(self) -> dict:
        return comfymeta.parse_graph(self.graph)


class Offer:
    """What the engine and the shelf offer, worked out once for a request: the model files and their families, each
    family's workflows, each workflow made ready for a model. A batch asks the same of each of its images.
    client: the engine as the request may ask it. New task's check and queueing use client.known(LISTS), which
    waits only for the model and LoRA lists, and only when the engine never gave them (it just started)."""

    def __init__(self, c, client: comfy.Client | None, shelf: Shelf | None):
        self.c, self.client, self.shelf = c, client, shelf
        self._sources: dict[int, tuple] = {}
        self._flows: dict[str, list[dict]] = {}
        self._ready: dict[tuple, tuple] = {}

    def source(self, row) -> Source:
        k = id(row)
        if k not in self._sources:
            self._sources[k] = (row, Source(row))  # the row is held: its id stays its own while the offer lives
        return self._sources[k][1]

    @functools.cached_property
    def files(self) -> dict:
        return shelf_mod.model_files(self.client)

    @functools.cached_property
    def models(self) -> dict[str, list[str]]:
        return shelf_mod.models(self.c, self.client)

    @functools.cached_property
    def family_of(self) -> dict[str, str]:
        return {f: k for k, fs in self.models.items() for f in fs}

    @functools.cached_property
    def options(self) -> dict:
        return self.client.options()

    @functools.cached_property
    def defs(self) -> dict:
        """Every node's definition (a template is read with them)."""
        return self.client.object_info(cache_s=300) if self.client else {}

    def flows(self, family: str) -> list[dict]:
        """A family's shelf workflows, each with what it is made of (its recipes written first, when missing)."""
        if family not in self._flows:
            if self.shelf and self.shelf.root:
                shelf_mod.ensure(self.c, self.client, self.shelf, family)
            self._flows[family] = [{"name": w["name"], "graph": w["graph"], "error": w["error"], "anatomy": Anatomy(w["graph"]) if w["graph"] else None}
                                   for w in (shelf_mod.workflows(self.client, self.shelf, family) if self.shelf else [])]
        return self._flows[family]

    def ready(self, w: dict, model: str | None) -> tuple[dict, Anatomy, list[dict]]:
        """A workflow made ready for a model: (graph, what it is made of, the files it names that ComfyUI lacks)."""
        key = (id(w["graph"]), model)
        if key not in self._ready:
            g, a = w["graph"], w["anatomy"]
            if model and a.loader:
                g = _companions(g, a, model, self.client)
            mine = copy.deepcopy(g)
            if encoders.apply(self.c, self.client, mine):  # the text encoders and VAEs you chose, in place of their other versions
                g = mine
            a = a if g is w["graph"] else Anatomy(g)
            self._ready[key] = (g, a, shelf_mod.missing(self.client, g), w["graph"])  # the workflow is held: its id stays its own
        return self._ready[key][:3]


def choose(c, row, client: comfy.Client, shelf: Shelf | None, model: str | None = None, name: str | None = None,
           prefer_shelf: bool = False, offer: Offer | None = None, origin: str | None = None) -> dict:
    """The model, family and workflow of a task: the named one (also an opened file), else the image's
    own workflow for a model of its family (unless prefer_shelf), else that family's first shelf
    workflow that can load the model. {model, loader, family, workflows, name, graph, anatomy, own, missing,
    problem, warning}"""
    o = offer or Offer(c, client, shelf)
    kind = next((x[len(converting.KIND):] for x in (name, origin) if x and x.startswith(converting.KIND)), None)
    if kind and (not name or name.startswith((converting.KIND, converting.TEMPLATE))):
        return _for_kind(c, row, client, kind, name, model, o)
    if name and name.startswith(converting.TEMPLATE):
        return _from_template(c, row, client, _template_for(name, model, origin), model, o)
    if isinstance(row, dict) and row.get(NO_WORKFLOW):
        raise GenError("This file has no ComfyUI workflow to start from.")
    s = o.source(row)
    src, sa = s.graph, s.anatomy
    files = o.files
    model = model or sa.model_file
    if model and files and model not in files:  # the same file in another folder (moved into its family's folder)
        model = families.find(model, list(files), pattern="") or model
    family = o.family_of.get(model) or families.of_file(model) or sa.family  # a name the lists don't have: told by its name
    if family not in families.FAMILIES and family != sa.family:
        family = sa.family  # a model of no known family: it can only go into the image's own workflow
    kind = files[model][2] if model in files else None
    flows = [dict(w) for w in o.flows(family)]
    order = families.fitting(family, model, [w["name"] for w in flows])  # Flux schnell's, Z-Image base's... first
    flows.sort(key=lambda w: order.index(w["name"]))
    if family == sa.family:
        gen = s.generation  # an enhanced image: its generation is its own workflow (Then enhance repeats the steps, when asked)
        flows.insert(0, {"name": OWN, "graph": gen or src, "error": None, "anatomy": Anatomy(gen) if gen else sa,
                         "label": f"This {'video' if _is_video_row(row) else 'image'}'s generation" if gen else None})
        if gen or src:  # the window keeps to what its source is: a video is offered no picture workflow, and back
            makes = media.kind_of_graph(gen or src)
            flows = [w for w in flows if w["name"] == OWN or not w["graph"] or media.kind_of_graph(w["graph"]) == makes]

    warning = None
    if name and name.startswith(FILE) and shelf and shelf.root and users.is_root():  # opened by you (root's own folder): it must be for this family
        w = shelf_mod.open_file(shelf, name[len(FILE):])
        w["anatomy"] = Anatomy(w["graph"]) if w["graph"] else None
        if w["graph"]:
            wf = w["anatomy"].family
            if wf in families.FAMILIES and wf != family:
                w["error"] = f"This workflow is for {families.label(wf)}. The model is {families.label(family)}."
            elif wf not in families.FAMILIES:
                warning = f"ComfyShelf could not tell which family this workflow is for. Check that the workflow is for {families.label(family)}."
        flows.append({"name": name, "graph": w["graph"], "error": w["error"], "anatomy": w["anatomy"]})
    for w in flows:  # a workflow that cannot load this kind of model file (loading.py)
        a_ = w["anatomy"]
        if not w["error"] and kind and a_ and a_.loader and not loading.can_load(a_.nodes[a_.loader.node]["class_type"], kind):
            w["error"] = f"for {shelf_mod.KIND_LABEL[a_.loader_kind]}"
    usable = [w for w in flows if not w["error"]]
    # a workflow made for this kind of file first (an all-in-one checkpoint: the one that loads checkpoints)
    usable.sort(key=lambda w: bool(kind and w["anatomy"] and w["anatomy"].loader_kind != kind))
    if prefer_shelf and len(usable) > 1 and is_own(usable[0]["name"]):
        usable = [w for w in usable if not is_own(w["name"])] + [w for w in usable if is_own(w["name"])]
    pick = next((w for w in flows if w["name"] == name), None) or (usable[0] if usable else None) or (flows[0] if flows else None)
    out = {"model": model, "loader": files[model][0] if model in files else None, "family": family,
           "workflows": [{"name": w["name"], "error": w["error"], "label": w.get("label")} for w in flows],
           "name": pick["name"] if pick else "", "graph": pick["graph"] if pick else None, "anatomy": pick["anatomy"] if pick else None,
           "own": bool(pick and is_own(pick["name"])), "missing": [], "problem": None, "warning": warning}
    if not pick:
        out["problem"] = f"no {families.label(family)} workflow" + ("" if shelf and shelf.root else ": set COMFYUI_DIR")
    elif pick["error"]:
        out["problem"] = f"{pick['name'].removeprefix(FILE)}: {pick['error']}"
    elif not out["own"]:
        out["graph"], out["anatomy"], out["missing"] = o.ready(pick, model)
    elif model and sa.loader and model != sa.model_file:  # the image's own workflow with another model: its other passes' files too
        g = _companions(src, sa, model, client)
        if g is not src:
            out["graph"], out["anatomy"] = g, Anatomy(g)
    return out


def _template_for(name: str, model: str | None, origin: str | None) -> str:
    """The template to use for a model picked in a template's window: this one, unless it was made for another model
    and one was made for this one (the window's first template first, then the others of its kind): FastH3 picked
    in MiniMax H3's window opens FastH3's template, and the base model back brings back the first."""
    rest = name[len(converting.TEMPLATE):]
    path = converting.split(rest)[0]
    try:
        wf = converting.read(path)
        own = converting.own_model(wf)
    except (OSError, ValueError):
        return name
    if not model or not own or families.form_key(own) == families.form_key(model):
        return name
    first = converting.split(origin[len(converting.TEMPLATE):])[0] if origin and origin.startswith(converting.TEMPLATE) else None
    found = converting.made_for(model, [{"path": first}] if first else []) or converting.made_for(model, converting.of_kind(converting.kind_of(wf)))
    if found:
        return converting.TEMPLATE + found
    # none made for this model: the window's first template, if another model brought this one (a template here
    # changes only with the model). Staying would keep a template made for that model, which may load another kind
    # of file (a checkpoint's template, then a diffusion model picked).
    return origin if first and first != path else name


def _for_kind(c, row, client: comfy.Client, kind: str, name: str | None, model: str | None, o: Offer) -> dict:
    """New task opened for a kind (text to video, image to image...) rather than from a template: the family is free.
    The template is the best one of that kind for the model (converting.by_kind), and the others that suit it are offered."""
    family = (o.family_of.get(model) or families.of_file(model)) if model else None
    asked = converting.split(name[len(converting.TEMPLATE):])[0] if name and name.startswith(converting.TEMPLATE) else None
    pick, mine = converting.by_kind(kind, model, family, asked, list(o.files))
    if not pick:
        what = converting.KINDS.get(kind, kind).lower()
        out = _from_template(c, row, client, converting.TEMPLATE, None, o)
        return {**out, "model": model, "family": family, "workflows": [], "name": converting.KIND + kind,
                "problem": f"ComfyShelf has no {what} workflow for {families.label(family) if family else 'any model'}."}
    out = _from_template(c, row, client, name if pick["path"] == asked else converting.TEMPLATE + pick["path"], model, o)
    now = out["workflows"][0]
    out["workflows"] = [now if t["path"] == pick["path"] else {"name": converting.TEMPLATE + t["path"], "error": None, "label": t["title"]} for t in mine]
    return out


def _from_template(c, row, client: comfy.Client, name: str, model: str | None, o: Offer) -> dict:
    """A template (converting.py), with this picture in its picture input when it has one: the template's model (or
    the one picked, of its family), workflow and settings; the picture's prompt to start from.
    upload: the picture, put into the engine's input folder when its jobs are queued (_hand_in)."""
    out = {"model": model, "loader": None, "family": None, "workflows": [{"name": name, "error": None, "label": None}], "name": name, "graph": None,
           "anatomy": None, "own": False, "missing": [], "problem": None, "warning": None, "upload": None, "parts": None}
    keys = row.keys() if hasattr(row, "keys") else ()
    path = Path(row["path"]) if "path" in keys and row["path"] else None  # a task (a job, no file yet) has none
    try:
        wf, out["parts"] = converting.workflow(name[len(converting.TEMPLATE):], o.defs.get)
        graph = canvas.to_api(wf, o.defs.get, random.Random(0))
    except (ValueError, canvas.CanvasError) as e:
        out["problem"] = str(e)
        return out
    upload = None
    if any(n.get("class_type") in converting.IMAGE_IN for n in graph.values()):
        if not row["id"] or path is None or media.is_video(path):
            out["problem"] = "This template works on pictures."
            return out
        from .inpaint import upload_name  # inpaint uses this module
        upload = upload_name(row["sha256"], path)
    shelf = (wf.get("extra") or {}).get("shelf") or {}
    out["workflows"][0]["label"] = shelf.get("title") or Path(name).stem.replace("_", " ")
    for n in graph.values():
        if n.get("class_type") in converting.IMAGE_IN:
            n["inputs"]["image"] = upload
    a = Anatomy(graph)
    files = o.files
    if not model and a.model_file and files:  # none picked: your default for its family and kind, else the template's own (defaults.py)
        from . import defaults
        model = defaults.for_slot(c, a.model_file, list(files))
    model = model or a.model_file
    if model and files and model not in files:  # yours under the same name in a folder of its own (diffusion_models/Wan/...)
        model = families.find(model, list(files), pattern="") or model
    out.update(model=model, loader=files[model][0] if model in files else None, family=a.family, upload=(str(path), upload) if upload else None)
    out["graph"], out["anatomy"], missing = o.ready({"graph": graph, "anatomy": a}, model)
    # the template says where its files come from (its nodes' models); the model is one of them here: it comes with it
    links = {m.get("name"): m for n in [*wf.get("nodes", []), *(x for sg in (wf.get("definitions") or {}).get("subgraphs") or [] for x in sg.get("nodes", []))]
             for m in (n.get("properties") or {}).get("models") or [] if isinstance(m, dict)}
    if model and files and model not in files and a.loader:
        missing = [{"node": a.loader.node, "key": a.loader.key, "file": model, "kind": "model", "folder": None, "url": None, "have": []}, *missing]
    out["missing"] = [m if m.get("url") or m["file"] not in links else {**m, "url": links[m["file"]].get("url"), "folder": links[m["file"]].get("directory")}
                      for m in missing]
    return out


def _loras(a: Anatomy) -> list[dict]:
    """The workflow's LoRAs as the window lists them."""
    return [{"name": l["name"], "strength": l["strength"], "clip": l["clip"]} for l in workflow.loras_of(a)]


def _lora_offer(c, client: comfy.Client, family: str, a: Anatomy, o: Offer | None = None) -> dict:
    """What can be added: the LoRAs the engine has for this family and those of no known family (lora_names_for), the family's own speed and quality LoRAs (with your file for each, None when it is not downloaded) and
    whether a LoRA can also change the text encoder in this workflow."""
    fam = families.FAMILIES.get(family)
    return {"lora_names": lora_names_for(c, client.options()["loras"], family),
            "lora_suggested": [{"label": l.label, "file": shelf_mod.lora_file(c, client, l), "strength": l.strength} for l in (fam.loras if fam else ())],
            "lora_clip": bool(a.loader and workflow.clip_beside(a.g, a.loader.node))}


def lora_names_for(c, names: list[str], family: str | None) -> list[str]:
    """The LoRAs that can go with a model of this family: its own (SDXL's go with Pony and Illustrious, which are
    SDXL), and those whose family nobody can tell (in no family's folder, with a name that says none). Another
    family's LoRA would do nothing, or harm: DMD2, an SDXL LoRA, is not offered for Z-Image."""
    if not family:
        return names
    over = shelf_mod.family_overrides(c) if c is not None else {}
    return [n for n in names if shelf_mod.family_source(n, over, {})[0] in ("", family)]


def _same_loras(want: list[dict], have: list[dict]) -> bool:
    """The same LoRAs at the same strengths, in any order: the order they are listed in changes no job (set_loras
    keeps those kept where they are)."""
    if len(want) != len(have) or {w["name"] for w in want} != {h["name"] for h in have}:
        return False
    by = {h["name"]: h for h in have}
    return all(float(w.get("strength", 1.0)) == by[w["name"]]["strength"]
               and (w.get("clip") is None or by[w["name"]]["clip"] is None or float(w["clip"]) == by[w["name"]]["clip"]) for w in want)


def _own_label(a: Anatomy) -> str | None:
    """The prompt's name when its words are a plain text that the workflow writes its prompts from (a template's
    "Your words", read by the prompt helper): typing there is not typing a prompt. None for an ordinary prompt."""
    first = next(iter(a.text["positive"].values()), None)
    n = a.nodes.get(first.node, {}) if first else {}
    title = ((n.get("_meta") or {}).get("title") or "").strip()
    return title if n.get("class_type", "").startswith("PrimitiveString") and title else None


def _fields(s: Source, ch: dict) -> dict:
    """What a task's fields hold for this source with this choice of model and workflow: its prompt, size,
    settings, LoRAs and seed (the window's fields, and what a batch keeps of each image)."""
    sa, sm = s.anatomy, s.meta
    a = ch.get("anatomy") or Anatomy(ch["graph"] or s.graph)
    # the image's own workflow: the words as typed there (editing replaces those; a fixed part before them stays);
    # another workflow: all of the image's prompt
    pos = _typed(a, "positive") if ch["own"] else _words(sa, "positive")
    # the negative: a negative prompt is written for one family's model (Wan's, LTX's, SDXL's quirks), so a workflow of
    # another family, a video template's above all, keeps its own; one of the image's family takes the image's
    neg_typed = _typed(a, "negative") if ch["own"] or ch["family"] != sa.family else {}
    row = s.row
    w, h = sa.latent_size() or ((row["width"], row["height"]) if row["id"] and row["width"] else (1024, 1024))
    size = (w, h) if ch["family"] == sa.family else _native_size(ch["family"], w, h)
    return {
        "anatomy": a,
        "prompt": {"kind": "gl" if _gl(a) else "text",
                   "editable": bool(a.text["positive"]), "negative_used": bool(a.text["negative"]),
                   "positive": pos["text"] if "text" in pos else sm["positive"], "g": pos.get("g", pos.get("text", "")), "l": pos.get("l", pos.get("text", "")),
                   "negative": neg_typed.get("text", neg_typed.get("g")) if neg_typed else (sm["negative"] or ""), "hash": sm["prompt_hash"]},
        "size": list(size), "resizable": a.size is not None,
        "settings": _settings(a), "passes": max(1, len(a.passes)),
        "prompt_label": _own_label(a),
        "prompt_names": [ps["label"] for ps in a.prompts] if len(a.prompts) > 1 else [],  # the main prompt's first
        "loras": _loras(a),
        "seed": sm["seed"], "seedable": "seed" in a.slots,
    }


def _is_video_row(row) -> bool:
    """The image New task opened from is a video (its picture cannot be described)."""
    keys = row.keys() if hasattr(row, "keys") else ()
    return bool("path" in keys and row["path"] and media.is_video(Path(row["path"])))


def _start_prompt(p: dict, source_family: str | None, ch: dict) -> None:
    """Where New task's prompt starts, in place. from_image: the image's own words, for Start from's "The image's
    prompt". A prompt written as tags (SDXL, SD 1.5) means little to a model that reads sentences (a video model,
    Flux): there the field starts empty, the tags shown under it, unless the workflow is the image's own."""
    from . import prompting
    p["from_image"] = p["positive"] if p["kind"] != "gl" else joined(p["g"], p["l"]) if p["g"] != p["l"] else p["g"]
    tags = lambda fam: prompting.style_for(fam).id == "tags"  # noqa: E731
    p["starts_empty"] = bool(p["editable"] and not ch.get("own") and p["from_image"] and tags(source_family) and not tags(ch.get("family")))
    if p["starts_empty"]:
        p.update(positive="", g="", l="")


def _enhancing(c, row, ch: dict, client: comfy.Client | None) -> dict:
    """What New task's Then enhance row needs: whether the workflow can be enhanced in the same job (a picture made
    from text), each step's missing files and nodes, the scale of the steps that enlarge, and the steps the source
    image was enhanced with."""
    from . import enhance
    from .attributes import storage
    can = bool(ch.get("graph")) and made_mod.from_text(ch["graph"])  # a picture made from noise (made.py: what Enhance can follow)
    keys = row.keys() if hasattr(row, "keys") else ()
    was = storage.image_values(c, "enhanced", users.profile_id(), row["sha256"]) if can and "sha256" in keys and row["sha256"] else None
    steps = enhance.profile("manual")["steps"]
    return {"can_enhance": can, "enhance_needs": enhance.needs(client) if can and client is not None else {},
            "enhance_scale": {st: float(v["scale"]) for st, v in steps.items() if v.get("scale")},
            "enhanced_as": enhance.steps_of(was[0]) if was else []}


def template_info(c, row, client: comfy.Client, shelf: Shelf | None = None, model: str | None = None, workflow: str | None = None,
                  prefer_shelf: bool = False, origin: str | None = None) -> dict:
    """What the New task window shows: models by family, the workflows for the chosen model's family,
    the prompt (editable), size, the settings that workflow has, its optional LoRAs, and the seed.
    origin: the workflow the window first opened with. The window keeps its kind (text to image, image to video...):
    the models offered are those of the families that have a workflow of that kind, and only the template's family
    when it opened with a template (a menu entry names its family). kind and origin go back with each answer."""
    o = Offer(c, client, shelf)
    s = o.source(row)
    try:
        opts, err, starting = o.options, None, False
        ch = choose(c, row, client, shelf, model, workflow, prefer_shelf, offer=o, origin=origin)
        mods = o.models
    except comfy.ComfyError as e:
        opts, err, starting, mods = None, str(e), e.starting, {}
        asked = workflow if workflow and workflow != OWN else None  # a template or workflow asked for stays asked for: never another in its place
        ch = {"model": model or s.anatomy.model_file, "family": s.anatomy.family, "workflows": [{"name": asked or OWN, "error": None}],
              "name": asked or OWN, "graph": s.graph, "anatomy": s.anatomy, "own": asked is None, "missing": [],
              "problem": "ComfyUI did not answer in time, so this workflow could not be read." if asked else None}
    f = _fields(s, ch)
    _start_prompt(f["prompt"], s.anatomy.family, ch)
    a = f.pop("anatomy")
    choices = {"sampler": (opts or {}).get("samplers", []), "scheduler": (opts or {}).get("schedulers", [])}
    for x in f["settings"]:
        if x["key"] in a.files:
            x["options"] = file_choices(client if opts else None, *a.files[x["key"]], x["value"])
        elif x["type"] == "select":
            x["options"] = choices[x["key"].split("@")[0]]
    # models: families that have a workflow recipe or files, the image's family first; "" = can't tell
    # each model as you name it: its alias, else its file name without folder or extension (A-Z by that)
    al = db.aliases(c)
    shown = lambda f: al.get(("model", comfymeta.strip_ext(f))) or comfymeta.strip_ext(f)  # noqa: E731
    groups = [g | {"files": sorted(({"file": f, "label": shown(f)} for f in g["files"]), key=lambda x: comfymeta.natural(x["label"]))}
              for g in families.grouped(mods, first=s.anatomy.family)]
    first = origin or (workflow if workflow and workflow.startswith(converting.KIND) else ch["name"])
    kind = first[len(converting.KIND):] if first.startswith(converting.KIND) else converting.kind_of(ch["graph"]) if ch.get("graph") else "t2i"
    from . import makes
    said = makes.overrides(c)
    groups = [g | {"files": [x for x in g["files"] if x["file"] == ch["model"] or kind in (makes.of(x["file"], g["family"] or None, said)[0] or [kind])]}
              for g in groups]  # the models that make this kind (one nobody can tell about: offered); the chosen one always
    if len(a.passes) >= 2:  # a high- and low-noise pair runs in two passes: its low file comes with its high one, never alone
        every = [x["file"] for g in groups for x in g["files"]]
        lows = {families.low_partner(f, every) for f in every} - {None, ch["model"]}
        groups = [g | {"files": [x for x in g["files"] if x["file"] not in lows]} for g in groups]
    groups = [g for g in groups if g["files"]]
    if first.startswith(converting.KIND):  # opened for a kind: every family with a workflow of that kind
        can = {t["family"] for t in converting.of_kind(kind)}
        groups = [g for g in groups if g["family"] in can]
    elif first.startswith(converting.TEMPLATE):  # a menu entry's template: its family, whatever model is picked
        groups = [g for g in groups if g["family"] == ch["family"]]
    elif kind != "t2i":  # only text to image has a workflow in every family: the others stay in theirs
        groups = [g for g in groups if g["family"] in (ch["family"], s.anatomy.family)]
    else:
        # every family with a picture workflow, and models of no known family (they go into the picture's own workflow)
        groups = [g for g in groups if g["family"] in families.FAMILIES or g["family"] in ("", ch["family"], s.anatomy.family)]
    return {
        "origin": first, "kind": kind, "kind_label": converting.KINDS.get(kind, kind),
        "image_id": row["id"], "thumb": db.media_url("thumb", row["id"], row["sha256"]) if row["id"] else None,
        "task_id": row.get("prompt_id") if isinstance(row, dict) else None,
        "attributes": creation.inherited(c, row, users.profile_id()),  # what its new images take from it
        "source_family": s.anatomy.family, "source_video": _is_video_row(row), "family": ch["family"], "family_label": families.label(ch["family"]),
        "model": ch["model"], "models": groups,
        "workflow": ch["name"], "workflows": ch["workflows"], "missing": ch["missing"], "problem": ch["problem"], "parts": ch.get("parts"),
        # Then enhance: offered for a picture made from text; what each step lacks, how much it enlarges, and the
        # steps the source image was enhanced with (As the image was)
        **_enhancing(c, row, ch, client if opts else None),
        # nodes the engine lacks (asked only of an engine that answered: one that did not has no definitions to go by)
        "nodes": nodes_needed.needs(nodes_needed.unknown_in_job(ch["graph"], o.defs.get)) if opts and ch.get("graph") else [],
        "archived": [r.rsplit("/", 1)[-1] for r in archive.from_archive(c, _as_chosen(ch))] if ch.get("graph") else [],
        "warning": ch.get("warning") or families.video_kind_warning(ch["model"], ch["anatomy"].model_file if ch.get("anatomy") else None),
        **f,
        **(_lora_offer(c, client, ch["family"], a, o) if opts is not None else {"lora_names": [], "lora_suggested": [], "lora_clip": False}),
        "comfy": {"ok": opts is not None, "error": err, "starting": starting, "url": client.url},
    }


# ---------------------------------------------------------------- seeds
def _as_chosen(ch: dict) -> dict:
    """The workflow as it would be queued with the model chosen: its loader names that model (its other passes'
    files follow it already). What the window's notes are about."""
    g, a = ch["graph"], ch.get("anatomy")
    if not (a and a.loader and ch.get("model")) or g.get(a.loader.node, {}).get("inputs", {}).get(a.loader.key) == ch["model"]:
        return g
    g = json.loads(json.dumps(g))
    g[a.loader.node]["inputs"][a.loader.key] = ch["model"]
    return g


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
        if b - a + 1 + len(out) > MAX_SEEDS:
            raise GenError(f"At most {MAX_SEEDS:,} seeds can be used for one image or video.")
        for s in range(a, b + 1):
            if s not in seen:
                seen.add(s)
                out.append(s)
    return out


def taken(c, sigs: list[str]) -> dict[str, str]:
    """Where jobs with these signatures are already, in this space: "kept" (an image in the library), "queued" (a job
    queued, or done less than DONE_GRACE ago: its image may not be read yet) or "trashed" (an image in the trash).
    A new job is not in it. One look for every 500, however many sources they come from."""
    out: dict[str, str] = {}
    P, sigs = users.profile_id(), list(dict.fromkeys(sigs))
    for i in range(0, len(sigs), 500):
        chunk = sigs[i:i + 500]
        q = ",".join("?" * len(chunk))
        queued = {r[0] for r in c.execute(f"""SELECT s.gen_sig FROM submissions s JOIN queue j ON j.id = s.prompt_id
                   WHERE j.profile = ? AND s.gen_sig IN ({q})
                   AND (s.status='queued' OR (s.status='done' AND s.created > ?))""", [P, *chunk, time.time() - DONE_GRACE])}
        # (by signature, not by space: the space's own index would read every image it has)
        made = {}
        for sig, missing in c.execute(f"SELECT gen_sig, missing FROM images INDEXED BY ix_images_sig WHERE missing IN {sql_in((IMG.PRESENT, IMG.TRASHED))} "
                                      f"AND profile=? AND gen_sig IN ({q})", [P, *chunk]):
            made[sig] = "kept" if missing == IMG.PRESENT or made.get(sig) == "kept" else "trashed"
        for sig in chunk:
            where = "kept" if made.get(sig) == "kept" else "queued" if sig in queued else made.get(sig)
            if where:
                out[sig] = where
    return out


def _taken(c, sigs: list[str]) -> tuple[set[str], set[str]]:
    """Which signatures already exist as images (in the library, not the trash), and which are queued or recently done."""
    t = taken(c, sigs)
    return {s for s, w in t.items() if w == "kept"}, {s for s, w in t.items() if w == "queued"}


def _companions(graph: dict, a: Anatomy, model: str, client: comfy.Client) -> dict:
    """The other passes of a two-pass workflow load the chosen model's own file for them when ComfyUI has it: its
    step-1 file, or a Wan 2.2 high-noise model's low-noise file (a GGUF one through the GGUF loader)."""
    out, main = None, a.model_file or ""
    for nid, n in graph.items():
        f = n.get("inputs", {}).get("unet_name")
        if nid == a.loader.node or not isinstance(f, str):
            continue
        if families.COMPANION.search(f):
            mine = families.companion(model, client.combo(n["class_type"], "unet_name"))
        elif main and families.low_partner(main, [f]):  # this pass loads the low-noise file of the workflow's own model
            have = [*client.combo("UNETLoader", "unet_name"), *client.combo(loading.gguf_of("UNETLoader"), "unet_name")]
            mine = families.low_partner(model, have)
        else:
            continue
        if mine and mine != f:
            out = out or json.loads(json.dumps(graph))
            loading.put(out[nid], mine, "unet_name")
    return out or graph


def _prepare(c, row, req: dict, client: comfy.Client | None, o: Offer) -> dict:
    """What a request makes of one source, before any seed: the workflow with every change but the seed, and the
    seeds to try first. Raises GenError when it cannot be done."""
    s = o.source(row)
    if client is None:  # tests and old callers: the image's own workflow
        ch = {"family": s.anatomy.family, "graph": s.graph, "anatomy": s.anatomy, "own": True, "missing": [], "problem": None, "name": OWN}
    else:
        ch = choose(c, row, client, o.shelf, req.get("model"), req.get("workflow"), offer=o)
    if ch["problem"]:
        raise GenError(ch["problem"])
    if ch["missing"]:
        if ch["name"].startswith(converting.TEMPLATE):
            raise GenError("This template needs files that ComfyUI does not have: " + ", ".join(_plain(m["file"]) for m in ch["missing"])
                           + ". New task offers them for download.")
        raise GenError(f"The workflow {families.label(ch['family'])}/{ch['name']} needs files that ComfyUI does not have: "
                       + ", ".join(_plain(m["file"]) for m in ch["missing"]) + ". The Workflows tool has the download links.")
    graph, a = ch["graph"], ch["anatomy"]
    edits: dict = {}
    sets = {k: v for k, v in (req.get("settings") or {}).items()  # a prompt's words may be emptied; a number may not
            if k in a.free and v is not None and (v != "" or k.startswith("text:")) and v != a.value(k)}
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
    if (ch.get("parts") or {}).get("written"):  # a prompt in parts: every part there before a job is made of it
        words = (p or {}).get("positive") if p and a.text["positive"] else _typed(a, "positive").get("text", "")
        wrong = prompt_parts.problem(words or "", ch["parts"]["value"])
        if wrong:
            raise GenError(wrong)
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
            gone = [n for n in new if client is not None and n not in o.options["loras"]]
            if gone:
                raise GenError("ComfyUI does not have " + ("this LoRA: " if len(gone) == 1 else "these LoRAs: ") + ", ".join(map(_plain, gone)) + ".")
            edits["loras"] = want
    seedable = "seed" in a.slots
    mode = req.get("seed_mode", "list") if seedable else "same"  # no seed to change (DisableNoise...): one job
    try:
        built = workflow.build(graph, seed=0 if seedable else None, anatomy=a, **edits)  # every job: this, with its own seed
    except ValueError as e:
        raise GenError(str(e)) from None
    if req.get("enhance"):  # Then enhance: the steps after the generation, in the same job (its seed's node stays where it is)
        if client is None:
            raise GenError("Enhancing in the same job needs the engine.")
        from . import enhance
        size = edits.get("size") or ((a.value_of(a.size["width"]), a.value_of(a.size["height"])) if a.size else (1024, 1024))
        built = enhance.after_generation(built, list(req["enhance"]), size, client)
    # a prompt with choices ({red|blue}): each job picks on its own (the same job, the same picks: done jobs are known)
    dyn = []
    if any(isinstance(v, str) and "{" in v and "|" in v for n in built.values() if isinstance(n, dict) for v in (n.get("inputs") or {}).values()):
        try:
            dyn = canvas.dynamic_inputs(built, o.defs.get)
        except comfy.ComfyError:
            pass  # the engine's node definitions not to be had: the text as written
    out = {"built": built, "slot": a.slots.get("seed"), "seedable": seedable, "edits": sorted(edits), "mode": mode, "upload": ch.get("upload"), "dyn": dyn,
           "count": max(1, min(int(req.get("count") or 1), MAX_SEEDS)), "next": (s.meta["seed"] or 0) + 1, "tried": 0,
           "send": [], "exist": [], "trashed": [], "queued": []}
    if mode == "same":
        out["seeds"] = [s.meta["seed"] or 0]
    elif mode == "list":
        out["seeds"] = parse_seed_spec(req.get("seed_spec") or "")
        if not out["seeds"]:
            raise GenError("Enter at least one seed.")
        if len(out["seeds"]) > MAX_SEEDS:
            raise GenError(f"At most {MAX_SEEDS:,} seeds can be used for one image or video.")
    elif mode in ("next", "random"):
        out["seeds"] = _more(out)
    else:
        raise GenError(f"unknown seed mode {mode}")
    return out


def _more(p: dict) -> list[int]:
    """The next seeds to try for "next" and "random", until the count asked for is new (or enough were tried)."""
    need = p["count"] - len(p["send"])
    if p["mode"] not in ("next", "random") or need <= 0 or p["tried"] >= p["count"] * 50:
        return []
    p["tried"] += need
    if p["mode"] == "next":
        p["next"] += need
        return list(range(p["next"] - need, p["next"]))
    return random_seeds(need)


def random_seeds(n: int) -> list[int]:
    """n random seeds, all different: the one way a new try's seeds are drawn (New task, Apply, a queued again run)."""
    return random.sample(range(SEED_MAX), n)


def _sort(c, plans: list[dict], seen: set) -> None:
    """Each source's jobs sorted into new (send), made already (exist: kept; trashed) and queued, its seeds first,
    then more for "next" and "random" until each has its count of new ones. A job several sources would make counts
    once (seen). Each round looks at the library and the queue once for every source together (taken)."""
    todo = [(p, p.pop("seeds")) for p in plans]
    while todo:
        jobs = []
        for p, seeds in todo:
            b, slot, dyn = p["built"], p["slot"], p.get("dyn")  # (building keeps every node where it is: the seed's too)
            if dyn:  # each job its own picks: its own graph, its own signature
                # each job picks by what it is, all of it (its picture, its prompt, its seed): the same job the same
                # picks, and two pictures with one seed picking apart (by the seed alone, every picture of seed 1 picked alike)
                made = [canvas.dynamic_resolved(g, dyn, random.Random(workflow.signature(g))) for g in (workflow.reseeded(b, seeds, slot) if p["seedable"] else [b])]
                jobs.append((p, [(s, g, workflow.signature(g)) for s, g in zip(seeds, made)]))
                continue
            jobs.append((p, list(zip(seeds, workflow.reseeded(b, seeds, slot), workflow.signatures(b, seeds, slot))) if p["seedable"]
                         else [(seeds[0], b, workflow.signature(b))]))
        where = taken(c, [sig for _, js in jobs for _, _, sig in js])
        for p, js in jobs:
            for seed, g, sig in js:
                if sig in seen:
                    continue
                seen.add(sig)
                w = where.get(sig)
                if w is None:
                    p["send"].append({"seed": seed, "graph": g, "sig": sig})
                else:
                    p["exist" if w == "kept" else w].append(seed)
        todo = [(p, more) for p in plans if (more := _more(p))]
    for p in plans:
        if p["mode"] in ("next", "random"):
            p["send"] = p["send"][:p["count"]]


def _finish(p: dict, client: comfy.Client | None) -> dict:
    """A source's plan as it is given: what ComfyUI would refuse said now (the jobs differ only in their seed)."""
    if p["send"] and client:
        try:
            problems = graph_mod.check(p["send"][0]["graph"], client.node)
        except comfy.ComfyError:
            problems = []  # ComfyUI unreachable: it says so when the jobs are sent
        if problems and not any(m.startswith("/object_info/") for m in client.missed):  # a node never described yet can't be checked
            raise GenError("; ".join(problems[:3]))
    return {k: p[k] for k in ("send", "exist", "trashed", "queued", "edits", "upload")}


def plan(c, row, req: dict, client: comfy.Client | None = None, shelf: Shelf | None = None, seen: set | None = None) -> dict:
    """Work out the jobs for a request; nothing is sent.

    req: model, workflow ("own" or a shelf workflow's name), prompt {positive | g, l, negative}, size [w, h],
         settings {cfg, steps, ...}, loras [{name, strength, clip}] (None: as the workflow has them), seed_mode ('same' | 'list' | 'random'),
         seed_spec (for 'list'), count (for 'random').
    seen: the jobs (signatures) counted already, by a batch's other images: one that would make the same job is not
    counted again, whether it would be new, made already or queued.
    {send: [{seed, graph, sig}], exist, trashed, queued: [seed], edits}"""
    p = _prepare(c, row, req, client, Offer(c, client, shelf))
    _sort(c, [p], set() if seen is None else seen)
    return _finish(p, client)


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


def _send(c, plans: list[tuple[dict, list[dict]]], client: comfy.Client, front: bool, attributes: dict | None = None,
          enhance: list[str] | None = None) -> tuple[int, list[str], Counter]:
    """Queue each source's jobs (row, its jobs), as one batch (automatic enhancement ranks within it) and one change
    to the queue: each at the end, or at the front (sent in reverse there, so they keep their order). A job queued
    or made since it was worked out (Queue pressed twice) is left out, under the queue's lock. The queue's worker
    hands jobs to engines; a job an engine refuses shows as failed in the Queue. (queued, prompt ids, left out by
    where they are: kept, trashed, queued)"""
    ids, batch, chosen, profile = [], uuid.uuid4().hex, Chosen(attributes), users.profile_id()
    with jobqueue.batch(c):
        now = taken(c, [j["sig"] for _, js in plans for j in js])
        late = Counter(now.values())
        plans = [(row, [j for j in js if j["sig"] not in now]) for row, js in plans]
        # a source's jobs differ by their seed alone: one prompt, given its values once, before any of the jobs
        # exists (each is handed over with its prompt's values); what is left is each job's own
        jobs = [(row, job, own) for row, js in plans if js for own in [_own(c, row, js[0]["graph"], chosen)] for job in js]
        for row, job, own in (reversed(jobs) if front else jobs):
            pid = jobqueue.add(c, job["graph"], front=front, inputs=job.get("inputs"), task=task_of(job["graph"], enhance),
                               also=lambda pid, row=row, job=job: c.execute(
                "INSERT INTO submissions(prompt_id, gen_sig, source_id, seed, created, kind, batch, profile) VALUES (?,?,?,?,?,'task',?,?)",
                (pid, job["sig"], row["id"], job["seed"], time.time(), batch, profile)))
            ids.append((pid, own))
        for pid, own in ids:
            jobvalues.give(c, pid, profile, own)
    ids = [pid for pid, _ in ids]
    c.commit()
    jobqueue.queued(c)  # queued: that is all this does. The queue's worker hands jobs to engines; a job an engine refuses shows as failed in the Queue
    return len(ids), ids, late


_UPLOADED = re.compile(r"shelf-([0-9a-f]{16})\.\w+")  # a library file in the engine's input folder (inpaint.upload_name)


def library_inputs(c, graph: dict) -> list[tuple[str, str]]:
    """The library's files a job loads from the engine's input folder, as (path here, name there): a video's earlier
    version (an artifact), the picture an image-to-image job started from. They go to the engine with the job
    (jobqueue.hand_in), so a job made again works on an engine whose input folder no longer has them."""
    out = {}
    for n in graph.values():
        for v in (n.get("inputs") or {}).values():
            m = isinstance(v, str) and _UPLOADED.fullmatch(v)
            if not m or v in out:
                continue
            lo, hi = m[1], m[1] + "g"  # every hash that starts so (an index range, not LIKE)
            for r in c.execute(f"""SELECT path FROM images WHERE sha256 >= ? AND sha256 < ? AND missing != {IMG.QUEUED} AND profile = ?
                                   UNION ALL SELECT path FROM artifacts WHERE sha256 >= ? AND sha256 < ? AND profile = ?""",
                               (lo, hi, users.profile_id(), lo, hi, users.profile_id())):
                if Path(r["path"]).is_file():
                    out[v] = r["path"]
                    break
    return [(p, name) for name, p in out.items()]


def task_of(graph: dict, steps: list[str] | None) -> str:
    """What a New task job does, as the Queue names it: its kind, and the steps it is enhanced with after it."""
    kind = converting.KINDS.get(converting.kind_of(graph), "New task")
    if not steps:
        return kind
    from .enhance import LABELS, ORDER
    names = [LABELS[st] for st in ORDER if st in steps]
    return f"{kind} · then {', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]}"


def queue(c, worked: dict, req: dict, client: comfy.Client | None = None) -> dict:
    """Queue the jobs worked out for a request (work_out, plan_many): its new ones. req: front, and attributes (what
    New task set for the attributes: Chosen)."""
    for _, p in worked["plans"]:  # the files a job loads go to the engine with it (jobqueue.hand_in), not now
        for j in p["send"]:
            given = [tuple(p["upload"])] if p.get("upload") else []
            j["inputs"] = given + [x for x in library_inputs(c, j["graph"]) if x[1] not in {g[1] for g in given}] or None
    sent, ids, late = _send(c, [(row, p["send"]) for row, p in worked["plans"]], client, bool(req.get("front")), req.get("attributes"), req.get("enhance"))
    return {"sent": sent, "skipped_existing": worked["exist"] + late["kept"], "skipped_trashed": worked["trashed"] + late["trashed"],
            "skipped_queued": worked["queued"] + late["queued"], "not_sent": worked["send"] - sent - sum(late.values()), "prompt_ids": ids, "error": None,
            "failed": worked["failed"], "reasons": worked["reasons"]}


def submit(c, row, req: dict, client: comfy.Client, shelf: Shelf | None = None) -> dict:
    """Queue what a request asks for, of one source."""
    return queue(c, _worked([(row, plan(c, row, req, client, shelf))]), req, client)


def _worked(plans: list[tuple], reasons: dict | None = None) -> dict:
    """Sources' plans, with what they come to: {plans: [(row, plan)], send, exist, trashed, queued (counts), failed,
    reasons (the most common first)}."""
    reasons = reasons or {}
    return {"plans": plans, **{k: sum(len(p[k]) for _, p in plans) for k in ("send", "exist", "trashed", "queued")},
            "failed": sum(reasons.values()), "reasons": [f"{n} × {why}" if n > 1 else why for why, n in sorted(reasons.items(), key=lambda x: -x[1])[:4]]}


_running: dict[str, Future] = {}
_running_lock = threading.Lock()


def work_out(c, req: dict, row, client: comfy.Client, shelf: Shelf | None) -> dict:
    """The jobs a request asks for (_worked): of a batch (req's image_ids, task_ids) or of one source (row(), called
    only then). Requests that ask the same at the same time share one working out: Queue pressed while the check of
    the same form is under way takes that check's jobs, and does not work them out again."""
    key = json.dumps([users.profile_id(), users.me(), {k: v for k, v in req.items() if k not in ("front", "attributes")}], sort_keys=True, default=str)
    with _running_lock:
        ahead = _running.get(key)
        if ahead is None:
            mine = _running[key] = Future()
    if ahead is not None:
        return ahead.result()
    try:
        if req.get("image_ids") or req.get("task_ids"):
            out = plan_many(c, req, client, shelf)
        else:
            r = row()
            out = _worked([(r, plan(c, r, req, client, shelf))])
        mine.set_result(out)
        return out
    except BaseException as e:
        mine.set_exception(e)
        raise
    finally:
        with _running_lock:
            _running.pop(key, None)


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


def batch_req(c, row, req: dict, client: comfy.Client, shelf: Shelf | None, offer: Offer | None = None) -> dict:
    """One image's request in a batch: the same as opening that image alone and changing what the batch changed.
    Each keeps its own prompt and size (at a new family's native area when the model's family differs) and, unless
    set for all, its model, settings and LoRAs. req's prompt sets a field for all; prompt_add adds text before or
    after each one's own (prepend, append); size sets it for all."""
    o = offer or Offer(c, client, shelf)
    ch = choose(c, row, client, shelf, req.get("model") or None, req.get("workflow") or None,
                prefer_shelf=bool(req.get("model")) and not is_own(req.get("workflow")), offer=o)
    t = _fields(o.source(row), ch)
    p = t["prompt"]
    prompt = _batch_prompt(p, req.get("prompt"), req.get("prompt_add")) if p["editable"] else None
    if not p["editable"] and (any(v is not None for v in (req.get("prompt") or {}).values()) or req.get("prompt_add")):
        raise GenError("The prompt of this workflow cannot be changed.")
    size = (req.get("size") or t["size"]) if t["resizable"] else None
    has = {s["key"] for s in t["settings"]}
    return {"model": ch["model"], "workflow": ch["name"], "prompt": prompt, "size": size,
            "settings": {k: v for k, v in (req.get("settings") or {}).items() if k in has and v not in (None, "")},
            "loras": req.get("loras"), "loras_mode": req.get("loras_mode"),
            "seed_mode": req.get("seed_mode", "same"), "seed_spec": req.get("seed_spec", ""), "count": req.get("count", 1)}


def _batch_rows(c, req: dict, client: comfy.Client | None = None):
    """The batch's images (image_ids) or ComfyUI jobs (task_ids), each as a row, or the reason it can't be one. Read
    a few hundred at a time, in the order asked."""
    def chunks(ids):
        return (ids[i:i + 500] for i in range(0, len(ids), 500))
    for ids in chunks(list(req.get("task_ids") or [])):
        got = {r["id"]: r["graph"] for r in c.execute(f"SELECT id, graph FROM queue WHERE id IN ({','.join('?' * len(ids))})", ids)}
        for pid in ids:
            yield {"id": None, "prompt_id": pid, "graph_json": got[pid]} if got.get(pid) else GenError("That job is no longer in the queue.")
    for ids in chunks(list(req.get("image_ids") or [])):
        got = {r["id"]: r for r in c.execute(f"SELECT * FROM images WHERE id IN ({','.join('?' * len(ids))}) AND missing != {IMG.QUEUED} "
                                             f"AND profile = {users.profile_id()}", ids)}  # a queued one: its job is the source
        for iid in ids:
            r = got.get(iid)
            yield r if r and r["graph_json"] else GenError("This file has no ComfyUI workflow.")


def plan_many(c, req: dict, client: comfy.Client, shelf: Shelf | None) -> dict:
    """Each image's (or job's) plan; the ones that can't be done are counted with their reasons (_worked). What the
    engine and the shelf offer is worked out once for all of them (Offer), and the library and the queue are looked
    at once for all their jobs (_sort)."""
    n = len(req.get("image_ids") or []) + len(req.get("task_ids") or [])
    if not n:
        raise GenError("No files are selected.")
    o, ready, reasons = Offer(c, client, shelf), [], {}
    for r in _batch_rows(c, req, client):
        try:
            if isinstance(r, GenError):
                raise r
            ready.append((r, _prepare(c, r, batch_req(c, r, req, client, shelf, o), client, o)))
        except (GenError, comfymeta.ParseError, ValueError) as e:
            reasons[str(e)] = reasons.get(str(e), 0) + 1
    _sort(c, [p for _, p in ready], set())  # seen: jobs counted once, however many images would make them
    plans = []
    for r, p in ready:
        try:
            plans.append((r, _finish(p, client)))
        except GenError as e:
            reasons[str(e)] = reasons.get(str(e), 0) + 1
    return _worked(plans, reasons)


def common(c, req: dict, client: comfy.Client, shelf: Shelf | None) -> dict:
    """What a batch's images have in common, for its window: each field's value when every image has the same,
    else None (it varies). With a model (and workflow) for all, as they would be with it."""
    rows = [r for r in _batch_rows(c, req, client) if not isinstance(r, GenError)]
    if not rows:
        raise GenError("No files are selected.")
    vals: dict[str, list] = {}
    keys: dict[str, set] = {"settings": set()}
    creatable_ids = [a.id for a in creation.creatable()]
    o = Offer(c, client, shelf)
    for r in rows[:MAX_JOBS]:
        try:
            s = o.source(r)
            try:
                ch = choose(c, r, client, shelf, req.get("model") or None, req.get("workflow") or None,
                            prefer_shelf=bool(req.get("model")) and not is_own(req.get("workflow")), offer=o)
            except comfy.ComfyError:  # the engine not answering: each image's own workflow, as its window shows it then
                ch = {"model": s.anatomy.model_file, "family": s.anatomy.family, "graph": s.graph, "anatomy": s.anatomy, "own": True}
            t = _fields(s, ch)
        except (GenError, comfymeta.ParseError, ValueError):
            continue
        p = t["prompt"]
        one = {"model": ch["model"], "seed": t["seed"], "size": list(t["size"]) if t["resizable"] else None,
               "positive": p["positive"] if p["editable"] and p["kind"] != "gl" else (p["g"] if p["editable"] and p["g"] == p["l"] else None),
               "g": p["g"] if p["editable"] else None, "l": p["l"] if p["editable"] else None,
               "negative": p["negative"] if p["editable"] else None}
        for k, v in one.items():
            vals.setdefault(k, []).append(v)
        attrs = creation.inherited(c, r, users.profile_id())
        for a in creatable_ids:
            vals.setdefault("attr:" + a, []).append(attrs.get(a))
        for x in t["settings"]:
            vals.setdefault("set:" + x["key"], []).append(x["value"])
            keys["settings"].add(x["key"])
        vals.setdefault("loras", []).append(t["loras"])
    n = len(vals.get("model", []))
    if not n:
        raise GenError("None of these files can be generated again.")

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
    return queue(c, plan_many(c, req, client, shelf), req, client)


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
