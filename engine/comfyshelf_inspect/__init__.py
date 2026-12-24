"""ComfyShelf's checkers in the engine (Inspect, app/inspection in ComfyShelf): built into the engine's image.

ShelfAsk shows an image to a vision model (a folder in models/LLM, run with transformers) with a question, and
answers what the model said. ShelfCount counts people, hands and faces with small detectors (models/ultralytics).
ShelfHADM sends the image to HADM's own container (ComfyShelf's checkers/hadm, at HADM_URL) and answers its boxes.
Both answer in their output's "inspection", which ComfyShelf reads from the job's history; ComfyShelf makes sense of
the answers, so these stay plain.

A vision model is kept loaded from one Inspect job to the next, and let go as soon as the engine runs anything else,
so generating finds the GPU's memory as it left it.
"""
from __future__ import annotations

import gc
import os
import threading

import numpy as np
import torch
from PIL import Image

import comfy.model_management as mm
import comfy.utils
import folder_paths

NODES = ("ShelfAsk", "ShelfCount", "ShelfHADM")
_lock = threading.Lock()
from .failing import its_own  # noqa: E402

# a checker's own failure is its answer (failing.py); out of memory still ends the job: the queue's to handle
_own = its_own(lambda e: bool(getattr(mm, "is_oom", lambda _e: isinstance(_e, getattr(mm, "OOM_EXCEPTION", ())))(e)))

_loaded: dict = {}  # the vision model in memory: {key: (model, processor)}
_detectors: dict = {}


def _models_dir() -> str:
    return folder_paths.models_dir


def _folders(sub: str, marker: str | None = None) -> list[str]:
    """Paths under models/<sub>: folders holding marker (a vision model's config.json), else files."""
    root = os.path.join(_models_dir(), sub)
    out = []
    for d, _dirs, files in os.walk(root):
        rel = os.path.relpath(d, root)
        if marker:
            if marker in files:
                out.append(os.path.join(sub, rel) if rel != "." else sub)
        else:
            out += [os.path.normpath(os.path.join(rel, f)) for f in files if f.endswith(".pt")]
    return sorted(out) or ["(none)"]


def release() -> None:
    """The vision model out of memory."""
    with _lock:
        if not _loaded:
            return
        _loaded.clear()
    gc.collect()
    mm.soft_empty_cache()


def _pil(image: torch.Tensor) -> Image.Image:
    return Image.fromarray(np.clip(255.0 * image[0].cpu().numpy(), 0, 255).astype(np.uint8)).convert("RGB")


def _sized(img: Image.Image, short_side: int, max_pixels: int) -> Image.Image:
    """Its shorter side at short_side (0: as it is), and no more than max_pixels in all (0: no limit)."""
    w, h = img.size
    k = short_side / min(w, h) if short_side else 1.0
    if max_pixels and w * h * k * k > max_pixels:
        k = (max_pixels / (w * h)) ** 0.5
    return img if abs(k - 1) < 1e-3 else img.resize((max(28, round(w * k)), max(28, round(h * k))), Image.LANCZOS)


class _Steps:
    """A stopping rule for generate(): counts the tokens for the progress bar, and stops on the engine's Stop."""

    def __init__(self, bar, total):
        self.bar, self.total, self.n = bar, total, 0

    def __call__(self, input_ids, scores, **kwargs):
        self.n += 1
        self.bar.update_absolute(min(self.n, self.total), self.total)
        return torch.full((input_ids.shape[0],), mm.processing_interrupted(), dtype=torch.bool, device=input_ids.device)


class ShelfAsk:
    CATEGORY = "ComfyShelf"
    FUNCTION = "ask"
    OUTPUT_NODE = True
    RETURN_TYPES = ("SHELF_INSPECTION",)

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "image": ("IMAGE",),
            "model": (_folders("LLM", "config.json"),),
            "prompt": ("STRING", {"multiline": True, "default": ""}),
            "system": ("STRING", {"multiline": True, "default": ""}),
            "checker": ("STRING", {"default": "vision"}),
            "device": (["gpu", "cpu"],),
            "max_tokens": ("INT", {"default": 2048, "min": 16, "max": 16384}),
            "short_side": ("INT", {"default": 1024, "min": 0, "max": 4096}),
            "max_pixels": ("INT", {"default": 1280 * 28 * 28, "min": 0, "max": 16777216}),
        }, "optional": {"only_with_people": ("SHELF_INSPECTION",)}}

    @_own
    def ask(self, image, model, prompt, system, checker, device, max_tokens, short_side, max_pixels, only_with_people=None):
        # (Counts could not look: this checker looks anyway, sooner than skip an image that may have people)
        if only_with_people is not None and not only_with_people.get("error") and not only_with_people.get("people"):
            out = {"checker": checker, "skipped": "No people in the image."}
            return {"ui": {"inspection": [out]}, "result": (out,)}
        from transformers import AutoModelForImageTextToText, AutoProcessor, StoppingCriteriaList
        path = os.path.join(_models_dir(), model)
        dev = mm.get_torch_device() if device == "gpu" else torch.device("cpu")
        key = (path, str(dev))
        with _lock:
            if key not in _loaded:
                _loaded.clear()
                mm.unload_all_models()  # the generation models make room
                gc.collect()
                mm.soft_empty_cache()
                proc = AutoProcessor.from_pretrained(path)
                net = AutoModelForImageTextToText.from_pretrained(path, dtype=torch.bfloat16).to(dev).eval()
                _loaded[key] = (net, proc)
            net, proc = _loaded[key]
        img = _sized(_pil(image), short_side, max_pixels)
        messages = ([{"role": "system", "content": [{"type": "text", "text": system}]}] if system else []) + [
            {"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}]
        text = proc.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = proc(text=[text], images=[img], return_tensors="pt").to(dev)
        bar = comfy.utils.ProgressBar(max_tokens)
        with torch.inference_mode():
            ids = net.generate(**inputs, max_new_tokens=max_tokens, do_sample=False,
                               stopping_criteria=StoppingCriteriaList([_Steps(bar, max_tokens)]))
        mm.throw_exception_if_processing_interrupted()
        said = proc.batch_decode(ids[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0]
        out = {"checker": checker, "text": said}
        return {"ui": {"inspection": [out]}, "result": (out,)}


_count_device: list[str | None] = [None]  # where Counts' detectors run here: the engine's card, else the processor


def _card() -> str:
    """The engine's card as the detectors' library names it (cuda:0, xpu:0), or cpu."""
    dev = mm.get_torch_device()
    kind = getattr(dev, "type", "cpu")
    return f"{kind}:{dev.index or 0}" if kind in ("cuda", "xpu") else "cpu"


def _predict(model, img, threshold):
    """One detector on one picture: on the engine's card, where the detectors' library can use it; on the processor
    if the card refuses (said once in the log), and from then on in this engine."""
    if _count_device[0] is None:
        _count_device[0] = _card()
    try:
        return model.predict(img, conf=threshold, device=_count_device[0], verbose=False)[0]
    except Exception as e:  # noqa: BLE001 - a card the library cannot use: the processor, as before
        if _count_device[0] == "cpu":
            raise
        print(f"[ComfyShelf] Counts cannot use {_count_device[0]} ({e}); it runs on the processor.")
        _count_device[0] = "cpu"
        return model.predict(img, conf=threshold, device="cpu", verbose=False)[0]


class ShelfCount:
    CATEGORY = "ComfyShelf"
    FUNCTION = "count"
    OUTPUT_NODE = True
    RETURN_TYPES = ("SHELF_INSPECTION",)

    @classmethod
    def INPUT_TYPES(cls):
        found = _folders("ultralytics")
        return {"required": {
            "image": ("IMAGE",), "people": (found,), "hands": (found,), "faces": (found,),
            "threshold": ("FLOAT", {"default": 0.4, "min": 0.05, "max": 0.95, "step": 0.05}),
            "checker": ("STRING", {"default": "counts"}),
        }}

    @_own
    def count(self, image, people, hands, faces, threshold, checker):
        from ultralytics import YOLO
        img = _pil(image)
        out = {"checker": checker, "boxes": {}}
        for what, name in (("people", people), ("hands", hands), ("faces", faces)):
            path = os.path.join(_models_dir(), "ultralytics", name)
            if path not in _detectors:
                _detectors[path] = YOLO(path)
            found = _predict(_detectors[path], img, threshold).boxes
            boxes = [[round(float(v), 1) for v in b] + [round(float(cf), 3)] for b, cf in zip(found.xyxy.tolist(), found.conf.tolist())]
            out[what], out["boxes"][what] = len(boxes), boxes
        return {"ui": {"inspection": [out]}, "result": (out,)}


class ShelfHADM:
    CATEGORY = "ComfyShelf"
    FUNCTION = "detect"
    OUTPUT_NODE = True
    RETURN_TYPES = ("SHELF_INSPECTION",)

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "image": ("IMAGE",), "parts": ("BOOLEAN", {"default": True}), "limbs": ("BOOLEAN", {"default": True}),
            "threshold": ("FLOAT", {"default": 0.5, "min": 0.05, "max": 0.95, "step": 0.05}),
            "checker": ("STRING", {"default": "hadm"}),
        }}

    @_own
    def detect(self, image, parts, limbs, threshold, checker):
        import io
        import json
        import urllib.error
        import urllib.request
        buf = io.BytesIO()
        _pil(image).save(buf, "PNG")
        url = os.environ.get("HADM_URL", "http://127.0.0.1:8290")
        out = {"checker": checker, "boxes": {}}
        for kind, on in (("local", parts), ("global", limbs)):
            if not on:
                continue
            req = urllib.request.Request(f"{url}/detect?kind={kind}&threshold={threshold}", data=buf.getvalue(), method="POST",
                                         headers={"content-type": "application/octet-stream",  # the key HADM asks (app/shelf_token.py)
                                                  **({"X-Shelf-Token": os.environ["SHELF_TOKEN"]} if os.environ.get("SHELF_TOKEN") else {})})
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
                    out["boxes"][kind] = json.loads(r.read())["boxes"]
            except urllib.error.HTTPError as e:
                raise RuntimeError(json.loads(e.read() or b"{}").get("error") or f"HADM answered {e.code}.") from None
            except (urllib.error.URLError, OSError):
                raise RuntimeError("HADM is not running. Root installs it in Tools > Inspect.") from None
        return {"ui": {"inspection": [out]}, "result": (out,)}


def _let_go_between_inspections() -> None:
    """The vision model let go when the engine runs a job without a checker in it."""
    import execution

    def other(prompt) -> bool:
        return not any(isinstance(n, dict) and n.get("class_type") == "ShelfAsk" for n in (prompt or {}).values())

    P = execution.PromptExecutor
    if hasattr(P, "execute_async"):  # every job goes through it (execute too), in the releases that have it
        run_async = P.execute_async

        async def execute_async(self, prompt, *args, **kwargs):
            if other(prompt):
                release()
            return await run_async(self, prompt, *args, **kwargs)

        P.execute_async = execute_async
    else:
        run = P.execute

        def execute(self, prompt, *args, **kwargs):
            if other(prompt):
                release()
            return run(self, prompt, *args, **kwargs)

        P.execute = execute


try:
    _let_go_between_inspections()
except Exception as e:  # noqa: BLE001 - a ComfyUI release that names these otherwise: the model stays until the next checker
    print(f"comfyshelf_inspect: not letting the vision model go between jobs ({e})")

NODE_CLASS_MAPPINGS = {"ShelfAsk": ShelfAsk, "ShelfCount": ShelfCount, "ShelfHADM": ShelfHADM}
NODE_DISPLAY_NAME_MAPPINGS = {"ShelfAsk": "Ask a vision model (ComfyShelf)", "ShelfCount": "Count people, hands, faces (ComfyShelf)",
                              "ShelfHADM": "Find malformed body parts with HADM (ComfyShelf)"}
