"""What the vision checkers share: their engine node (ShelfAsk: an image and a question to a vision model, which
answers in words) and reading a model's answer."""
from __future__ import annotations

import json
import re

from .. import GB, File, Model

NODE = "ShelfAsk"
HF = "https://huggingface.co/{repo}/resolve/{rev}/{name}"


def hf_model(id: str, label: str, repo: str, rev: str, files: dict[str, int], licence: str = "", gpu_gb: float = 0) -> Model:
    """A Hugging Face model folder, pinned to a revision: files {name: size in bytes}, into LLM/<its name>."""
    return Model(id, label, f"LLM/{repo.split('/')[-1]}", tuple(File(HF.format(repo=repo, rev=rev, name=n), n, s) for n, s in files.items()),
                 f"https://huggingface.co/{repo}", licence, gpu_gb)


def ask(g: dict, key: str, image: list, folder: str, prompt: str, opts: dict, device: str, gate: list | None, checker: str,
        system: str = "") -> str:
    """The ShelfAsk node of one checker's job: its id. gate: the counts node's output, to skip images without people."""
    node = {"class_type": NODE, "inputs": {
        "image": image, "model": folder, "prompt": prompt, "system": system, "checker": checker, "device": device,
        "max_tokens": int(opts.get("max_tokens") or 2048), "short_side": int(opts.get("short_side") or 0), "max_pixels": 1280 * 28 * 28}}
    if gate:
        node["inputs"]["only_with_people"] = gate
    g[key] = node
    return key


def first_json(text: str):
    """The first JSON object in a model's answer (after any reasoning), or None."""
    for m in re.finditer(r"\{", text):
        depth = 0
        for i in range(m.start(), len(text)):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            if depth == 0:
                try:
                    return json.loads(text[m.start():i + 1])
                except ValueError:
                    break
    return None


def gb(n: int) -> str:
    return f"{n / GB:.1f} GB"
