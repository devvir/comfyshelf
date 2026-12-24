"""Which loader node a model file needs, and how a loader node takes another file. The one place for the rule:
New task, templates, the canvas's jobs, recipes and two-pass workflows all set files through put().

A file goes into a loader of the class its kind needs:
- a GGUF file (any .gguf) into the GGUF loader of the node's kind, and a plain file back into ComfyUI's own loader;
- a checkpoint into a workflow that loads a diffusion model: a checkpoint loader takes that loader's place (it gives
  the model from its first output too, and the workflow's own text encoder and VAE stay);
- a diffusion model into a workflow that loads checkpoints cannot go: the workflow would need a text encoder and a
  VAE of its own (LoaderError).
Each class keeps only the inputs it has, and gets the ones it needs."""
from __future__ import annotations

from . import families
from .families import CHECKPOINT, DIFFUSION, loader_kind

GGUF = {"UNETLoader": "UnetLoaderGGUF", "CLIPLoader": "CLIPLoaderGGUF", "DualCLIPLoader": "DualCLIPLoaderGGUF"}  # ComfyUI's -> ComfyUI-GGUF's
PLAIN = {v: k for k, v in GGUF.items()}
CHECKPOINT_LOADER = "CheckpointLoaderSimple"
MODEL_LOADERS = tuple(cls for cls, _key, _kind in families.MODEL_LOADERS)  # a main model's
FILE_KEYS = {"CheckpointLoaderSimple": ("ckpt_name",), "UNETLoader": ("unet_name",), "UnetLoaderGGUF": ("unet_name",),
             "CLIPLoader": ("clip_name",), "CLIPLoaderGGUF": ("clip_name",),
             "DualCLIPLoader": ("clip_name1", "clip_name2"), "DualCLIPLoaderGGUF": ("clip_name1", "clip_name2")}
_ONLY = {"UnetLoaderGGUF": {"weight_dtype"}, "CLIPLoaderGGUF": {"device"}, "DualCLIPLoaderGGUF": {"device"}}  # inputs a GGUF loader lacks
_NEEDS = {"UNETLoader": {"weight_dtype": "default"}}  # inputs ComfyUI's loader needs that its GGUF one has not


class LoaderError(ValueError):
    pass


def is_gguf(file: str | None) -> bool:
    return isinstance(file, str) and file.lower().endswith(".gguf")


def gguf_of(class_type: str | None) -> str | None:
    """The GGUF loader of a loader's kind (its files are offered too): None when it has none."""
    return GGUF.get(class_type or "")


def class_for(class_type: str, file: str, kind: str | None = None) -> str:
    """The loader class this node needs to load this file. kind: the file's (CHECKPOINT or DIFFUSION), when known."""
    if kind == CHECKPOINT and class_type in MODEL_LOADERS and loader_kind(class_type) == DIFFUSION:
        return CHECKPOINT_LOADER
    if kind == DIFFUSION and loader_kind(class_type) == CHECKPOINT:
        raise LoaderError(f"This workflow loads {CHECKPOINT} models. The chosen model is a {DIFFUSION} model.")
    if is_gguf(file):
        return GGUF.get(class_type, class_type)
    return PLAIN.get(class_type, class_type)


def can_load(class_type: str, kind: str | None) -> bool:
    """Whether a workflow whose model loader is of this class can load a model file of this kind."""
    try:
        class_for(class_type, "", kind)
        return True
    except LoaderError:
        return False


def put(node: dict, file: str, key: str | None = None, kind: str | None = None) -> None:
    """A loader node (API format: class_type, inputs) set to load this file: its class changed as the file needs,
    with the inputs that class has. key: which file input, where a loader has two (DualCLIPLoader); else its first."""
    was = node["class_type"]
    cls = class_for(was, file, kind)
    keys = FILE_KEYS.get(was, ())
    key = key or (keys[0] if keys else None)
    if key is None:
        raise LoaderError(f"{was} loads no model file.")
    if cls == was:
        node["inputs"][key] = file
        return
    if cls == CHECKPOINT_LOADER:
        node["class_type"], node["inputs"] = cls, {"ckpt_name": file}
        return
    ins = {k: v for k, v in node["inputs"].items() if k not in _ONLY.get(cls, ())}
    node["class_type"], node["inputs"] = cls, {**ins, **{k: v for k, v in _NEEDS.get(cls, {}).items() if k not in ins}, key: file}


def ggufs(job: dict) -> None:
    """Every loader of a job given a GGUF file (or a plain one, on a GGUF loader) made the loader that reads it.
    Where the GGUF nodes are not installed the job names them, and the queueing window says which nodes are missing."""
    for n in job.values():
        cls = n.get("class_type")
        for key in FILE_KEYS.get(cls, ()):
            v = (n.get("inputs") or {}).get(key)
            if isinstance(v, str) and (is_gguf(v) != (cls in PLAIN)):
                put(n, v, key)
                break
