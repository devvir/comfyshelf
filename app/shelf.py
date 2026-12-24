"""ComfyShelf's workflows: API-format files in ComfyUI's user/default/workflows/shelf/<Family>/<name>.json.

Every family gets its recipes (families.py) written there when they're missing, with your model
of that kind and the text encoders, VAEs and default-on LoRAs matched to the files ComfyUI has. After that each
file is yours: run a task, open it from the queue in ComfyUI, edit it, and export (API) over the
same file. What a file needs and ComfyUI doesn't have is reported, with where to download it, or
which of your files to use instead (written into the file).
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from . import comfy, db, families
from .anatomy import Anatomy
from .families import FAMILIES
from .graph import Graph
from .workflow import add_lora

# the inputs that name a model file. model_name is the upscalers' (UpscaleModelLoader, LatentUpscaleModelLoader); other
# nodes use it for a name that is not a file (an online model), so it counts only when it has a model file's ending
FILE_KEYS = ("ckpt_name", "unet_name", "clip_name", "clip_name1", "clip_name2", "clip_name3", "clip_name4", "vae_name", "lora_name", "model_name")
MODEL_FILE = re.compile(r"\.(safetensors|sft|ckpt|pt|pth|bin|gguf|onnx)$", re.I)


def names_file(key: str, v: object) -> bool:
    """Whether this input's value names a model file."""
    return isinstance(v, str) and (key != "model_name" or bool(MODEL_FILE.search(v)))
LORA_LIST = ("LoraLoaderModelOnly", "lora_name")
MAP = "file_map:"  # settings key prefix: a LoRA's wanted file -> the user's file to use instead


class Shelf:
    def __init__(self, root: Path | None):
        self.root = root

    def folder(self, family: str) -> Path:
        return self.root / families.label(family)

    def family_of_folder(self, name: str) -> str | None:
        for k, f in FAMILIES.items():
            if f.label.lower() == name.lower():
                return k
        return families.match(name)

    def workflows(self, family: str) -> list[dict]:
        """[{name, graph, error}] of a family, txt2img first."""
        if not self.root:
            return []
        out, own = [], self.folder(family).name.lower()
        dirs = [d for d in (self.root.iterdir() if self.root.is_dir() else []) if d.is_dir() and self.family_of_folder(d.name) == family]
        # a name is one workflow: the family's own folder first, and a file of the same name in another folder that is
        # also this family's (a family that was two: P-H3 beside MiniMax H3) says which folder it is from
        for d in sorted(dirs, key=lambda d: (d.name.lower() != own, d.name.lower())):
            for p in sorted(d.glob("*.json")):
                w = read(p)
                if any(x["name"] == w["name"] for x in out):
                    w["name"] = f"{w['name']} ({d.name})"
                out.append(w)
        return sorted(out, key=lambda w: (w["name"] != "txt2img", w["name"].lower()))

    def write(self, family: str, name: str, graph: dict) -> Path:
        if family not in FAMILIES:  # a family's folder, never a path of the caller's making
            raise ValueError(f'"{family}" is not a model family.')
        p = self.folder(family) / f"{name}.json"
        if p.resolve().parent != self.folder(family).resolve():
            raise ValueError(f'"{name}" is not a workflow name.')
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(graph, indent=2))
        os.replace(tmp, p)
        return p


def read(p: Path) -> dict:
    w = {"name": p.stem, "path": str(p), "graph": None, "error": None}
    try:
        g = json.loads(p.read_text())
    except (OSError, ValueError):
        w["error"] = "can't read it"
        return w
    if isinstance(g, dict) and "nodes" in g and "links" in g:
        w["error"] = "saved in the editor's format: export it as API"
        return w
    try:
        a = Anatomy(g)
    except Exception as e:
        w["error"] = str(e)
        return w
    if not a.text["positive"]:
        w["error"] = "can't find its prompt node"
        return w
    w["graph"] = g
    return w


# ---------------------------------------------------------------- other workflows of yours
def user_workflows(shelf: Shelf) -> list[dict]:
    """The .json files in ComfyUI's workflows folder outside the shelf: [{path, family, error}]."""
    root = shelf.root.parent if shelf.root else None
    out = []
    for p in sorted(root.rglob("*.json")) if root and root.is_dir() else []:
        if shelf.root in p.parents:
            continue
        w = read(p)
        fam = Anatomy(w["graph"]).family if w["graph"] else None
        out.append({"path": p.relative_to(root).as_posix(), "family": fam, "label": families.label(fam) if fam else None, "error": w["error"]})
    return out


def open_file(shelf: Shelf, rel: str) -> dict:
    """A workflow from ComfyUI's workflows folder (nothing outside it)."""
    root = shelf.root.parent.resolve()
    p = (root / rel).resolve()
    if root not in p.parents or p.suffix != ".json" or not p.is_file():
        return {"name": rel, "graph": None, "error": "not a workflow in ComfyUI's workflows folder"}
    return read(p)


def add_to_shelf(shelf: Shelf, rel: str, family: str) -> str:
    """Copy an opened workflow into the shelf, as one of its family's workflows."""
    w = open_file(shelf, rel)
    if not w["graph"]:
        raise ValueError(w["error"])
    name = Path(rel).stem
    names = {x["name"] for x in shelf.workflows(family)}
    base, n = name, 2
    while name in names:
        name, n = f"{base}-{n}", n + 1
    shelf.write(family, name, w["graph"])
    return name


# ---------------------------------------------------------------- your files
FAMILY_SET = "family:"  # settings key prefix: a model or LoRA file -> the family you said it is
NOT_A_MODEL = "none"     # ...or that it isn't a model to generate with (a detector in diffusion_models...)


_families: tuple[float, object, dict[str, str]] = (0.0, None, {})  # when read, from which database, what


def known_families(c) -> dict[str, str]:
    """Model file -> family, from the images made with it (the most common family wins). Read from the library at
    most every few seconds: a batch of a thousand images asks a few thousand times."""
    global _families
    at, path, out = _families
    if path == db._path and time.time() - at < 10:
        return out
    out = {}
    for r in c.execute("""SELECT model_file, family FROM images WHERE model_file IS NOT NULL AND family IS NOT NULL
                          GROUP BY model_file, family ORDER BY COUNT(*)"""):
        out[r["model_file"]] = r["family"]
    _families = (time.time(), db._path, out)
    return out


def family_overrides(c) -> dict[str, str]:
    return {r["key"][len(FAMILY_SET):]: r["value"] for r in c.execute("SELECT key, value FROM settings WHERE key LIKE ?", (FAMILY_SET + "%",))}


def set_family(c, file: str, family: str | None) -> None:
    if family:
        db.set_setting(c, FAMILY_SET + file, family)
    else:
        c.execute("DELETE FROM settings WHERE key=?", (FAMILY_SET + file,))
    c.commit()


def family_source(file: str, overrides: dict, known: dict) -> tuple[str, str | None]:
    """(family or "", how it was told: set / folder / name / images)."""
    if file in overrides:
        return overrides[file], "set"
    parts = file.replace("\\", "/").split("/")
    for folder in parts[:-1]:
        f = families.match(folder)
        if f:
            return families.refine(f, parts[-1]), "folder"
    f = families.match(parts[-1])
    if f:
        return f, "name"
    for i, part in enumerate(parts):  # Wan: its folder, else its name
        if (f := families.other_match(part)):
            return f, "folder" if i < len(parts) - 1 else "name"
    if file in known:
        return known[file], "images"
    return "", None


def model_files(client: comfy.Client) -> dict[str, tuple[str, str, str]]:
    """Every checkpoint and diffusion model ComfyUI has (GGUF included): file -> (loader, input, kind)."""
    out = {}
    for cls, key, kind in families.MODEL_LOADERS:
        for f in client.combo(cls, key):
            out.setdefault(f, (cls, key, kind))
    return out


def models(c, client: comfy.Client) -> dict[str, list[str]]:
    """Model files by family ("" = can't tell)."""
    over, known = family_overrides(c), known_families(c)
    out: dict[str, list[str]] = {}
    for f in model_files(client):
        if families.COMPANION.search(f):  # a pass of a two-pass workflow, not a model to pick
            continue
        fam = family_source(f, over, known)[0]
        if fam != NOT_A_MODEL:
            out.setdefault(fam, []).append(f)
    return {k: sorted(v, key=str.casefold) for k, v in out.items()}


def lora_file(c, client: comfy.Client, lora: families.Lora) -> str | None:
    """Your file for one of a family's LoRAs: the one you said, the same name, or one named alike."""
    have = client.combo(*LORA_LIST)
    mapped = db.get_setting(c, MAP + lora.artifact.file)
    if mapped in have:
        return mapped
    return families.find(lora.artifact.file, have, lora.artifact.alike)


def set_lora_file(c, wanted: str, use: str | None) -> None:
    if use:
        db.set_setting(c, MAP + wanted, use)
    else:
        c.execute("DELETE FROM settings WHERE key=?", (MAP + wanted,))
    c.commit()


# ---------------------------------------------------------------- creating and checking
def _last_model(c, family: str, have: list[str]) -> str | None:
    for r in c.execute("SELECT model_file FROM images WHERE family=? AND model_file IS NOT NULL ORDER BY made_at DESC LIMIT 200", (family,)):
        if r["model_file"] in have:
            return r["model_file"]
    return have[0] if have else None


def create(c, client: comfy.Client, shelf: Shelf, family: str, name: str) -> Path:
    """Write a recipe with your last-used model of its kind (else the template's), your copies of its
    text encoders and VAE (GGUF ones too), and the LoRAs that are on by default."""
    g = families.recipe(family, name)
    a = Anatomy(g)
    files = model_files(client)
    mine = [f for f in models(c, client).get(family, []) if files[f][2] == a.loader_kind]
    meant = [f for f in mine if families.fitting(family, f, families.recipes(family))[0] == name]  # NitroFusion2's own...
    model = _last_model(c, family, meant) or _last_model(c, family, mine) or families.recipe_model(family, name)
    a.set_model(g, model, files[model][0] if model in files else None)
    for n in g.values():
        for key in FILE_KEYS:
            wanted = n["inputs"].get(key)
            if not names_file(key, wanted):
                continue
            if key in ("ckpt_name", "unet_name") and not (isinstance(wanted, str) and families.COMPANION.search(wanted)):
                continue
            if not isinstance(wanted, str):
                continue
            found = (families.companion(model, client.combo(n["class_type"], key)) if families.COMPANION.search(wanted) else None) \
                or families.find(wanted, client.combo(n["class_type"], key))
            if found:
                n["inputs"][key] = found
                continue
            gguf = families.GGUF_OF.get(n["class_type"])
            found = families.find(wanted, client.combo(gguf, key)) if gguf else None
            if found:  # a GGUF text encoder: its loader instead
                n["class_type"] = gguf
                n["inputs"].pop("device", None)
                n["inputs"][key] = found
    after, gr = a.loader.node, Graph(g)
    for lora in FAMILIES[family].loras:
        f = lora_file(c, client, lora) if lora.default_on else None
        if f:
            after = add_lora(gr, after, f, lora.strength)
    return shelf.write(family, name, gr.api())


def ensure(c, client: comfy.Client, shelf: Shelf, family: str) -> None:
    """Create the recipes a family doesn't have yet."""
    if not shelf.root or family not in FAMILIES:
        return
    names = {w["name"] for w in shelf.workflows(family)}
    for name in families.recipes(family):
        if name not in names:
            create(c, client, shelf, family, name)


def resolve(client: comfy.Client, graph: dict) -> bool:
    """Files a workflow names that ComfyUI has under the same name in another folder (downloaded after
    the workflow was written, into loras/Z-Image/...): use those. True when something changed."""
    changed = False
    for n in graph.values():
        if not isinstance(n, dict):
            continue
        for key in FILE_KEYS:
            v = n.get("inputs", {}).get(key)
            if not names_file(key, v) or "{" in v:
                continue
            have = client.combo(n["class_type"], key)
            if not have or v in have:
                continue
            found = families.find(v, have, pattern="")  # the same name only: a look-alike is yours to pick
            if not found:  # the list may be older than a file moved since (into a folder of your own): asked again
                have = client.fresh_combo(n["class_type"], key)
                if v in have:
                    continue
                found = families.find(v, have, pattern="")
            if found:
                n["inputs"][key] = found
                changed = True
    return changed


def workflows(client: comfy.Client, shelf: Shelf, family: str) -> list[dict]:
    """A family's shelf workflows, with the files you've since added found and written in."""
    out = shelf.workflows(family)
    for w in out:
        if w["graph"] and not w["error"] and resolve(client, w["graph"]):
            shelf.write(family, w["name"], w["graph"])
    return out


def missing(client: comfy.Client, graph: dict) -> list[dict]:
    """The files a workflow names that ComfyUI doesn't have, with where to get them and what you have
    instead. Not the model: each task picks its own."""
    out = []
    loader = Anatomy(graph).loader
    for nid, n in graph.items():
        if not isinstance(n, dict):
            continue
        for key in FILE_KEYS:
            v = n.get("inputs", {}).get(key)
            if not names_file(key, v) or (loader and (nid, key) == (loader.node, loader.key)):
                continue
            have = client.combo(n["class_type"], key)
            if have and not families.present(v, have):  # the list may be older than a file moved or downloaded since
                have = client.fresh_combo(n["class_type"], key)
            if not have or families.present(v, have):  # an unknown node (no list) can't be checked
                continue
            dl = families.download(v) or {}
            out.append({"node": nid, "key": key, "file": v, "kind": FILE_KIND.get(key, "text encoder"),
                        "folder": dl.get("folder"), "url": dl.get("url"), "have": have})
    return out


def fix_file(shelf: Shelf, family: str, name: str, node: str, key: str, use: str) -> None:
    """Write which of your files a workflow should use."""
    w = next((x for x in shelf.workflows(family) if x["name"] == name), None)
    if not w or not w["graph"] or node not in w["graph"]:
        raise ValueError("no such workflow or node")
    w["graph"][node]["inputs"][key] = use
    shelf.write(family, name, w["graph"])


FILE_KIND = {"vae_name": "VAE", "lora_name": "LoRA", "unet_name": "diffusion model", "ckpt_name": "checkpoint", "model_name": "upscale model"}


# ---------------------------------------------------------------- the Workflows tab
KIND_LABEL = {families.CHECKPOINT: "checkpoints", families.DIFFUSION: "diffusion models"}


def overview(c, client: comfy.Client, shelf: Shelf) -> dict:
    """Families you have models for: workflows (created when missing), files to fix, optional LoRAs.
    The others: what they are and where to get their main model."""
    mods, files = models(c, client), model_files(client)
    fams = []
    for key, fam in FAMILIES.items():
        have = mods.get(key, [])
        if not have:  # what it is and where to get it; its workflows are written once you have a model
            names = families.recipes(key)
            main = families.recipe_model(key, names[0])
            fams.append({"family": key, "label": fam.label, "note": fam.note, "models": 0,
                         "recipes": [w["name"] for w in shelf.workflows(key)] or names, "get": {"file": main} | (families.download(main) or {})})
            continue
        ensure(c, client, shelf, key)
        wfs = []
        for w in workflows(client, shelf, key):
            kind = Anatomy(w["graph"]).loader_kind if w["graph"] else None
            usable = [f for f in have if files[f][2] == kind]
            wfs.append({"name": w["name"], "path": w["path"], "error": w["error"], "kind": KIND_LABEL.get(kind, kind),
                        "models": len(usable), "missing": missing(client, w["graph"]) if w["graph"] else []})
        loras = []
        for l in fam.loras:
            f = lora_file(c, client, l)
            loras.append({"key": l.key, "label": l.label, "wanted": l.artifact.file, "file": f,
                          "url": (families.download(l.artifact.file) or {}).get("url"),
                          "have": [] if f else client.combo(*LORA_LIST)})
        ok = [w for w in wfs if w["error"] is None and not w["missing"] and w["models"]]
        fams.append({"family": key, "label": fam.label, "note": fam.note, "models": len(have), "workflows": wfs, "loras": loras, "ready": bool(ok),
                     "attention": bool(have) and (not ok or any(w["error"] or w["missing"] for w in wfs) or any(not l["file"] for l in loras))})
    return {"families": fams, "folder": str(shelf.root) if shelf.root else None}
