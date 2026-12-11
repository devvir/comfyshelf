"""Inspect's engine nodes (engine/comfyshelf_inspect) at work in the built engine: CI pipes this into the engine's
Python. Tiny stand-ins (random weights) for the vision models and the detectors, from pinned revisions, show that
the nodes load a model, answer and count with the transformers and ultralytics the engine is built with. What the
answers say is meaningless; that they come back in the shape ComfyShelf reads is the point."""
import os
import sys
import tempfile

sys.path.insert(0, "/opt/comfyui")
sys.path.insert(0, "/opt/comfyui/custom_nodes")

import torch  # noqa: E402
from huggingface_hub import snapshot_download  # noqa: E402

from comfy.cli_args import args  # noqa: E402

args.cpu = True  # as the engine runs on CI (its command line is not this script's)
import folder_paths  # noqa: E402

root = tempfile.mkdtemp()
folder_paths.models_dir = root
TINY = {"tiny-qwen2.5-vl": ("trl-internal-testing/tiny-Qwen2_5_VLForConditionalGeneration", "a2ae4f40e2b25c3b89a204dc3ed798b4ebc20318"),
        "tiny-qwen3-vl": ("trl-internal-testing/tiny-Qwen3VLForConditionalGeneration", "de6ab9a29f6abaf816cf177b647ca89793c4aa98")}
for name, (repo, rev) in TINY.items():
    snapshot_download(repo, revision=rev, local_dir=os.path.join(root, "LLM", name))
from ultralytics import YOLO  # noqa: E402
for sub, yaml, out in (("bbox", "yolov8n.yaml", "hand.pt"), ("bbox", "yolov8n.yaml", "face.pt"), ("segm", "yolov8n-seg.yaml", "person.pt")):
    os.makedirs(os.path.join(root, "ultralytics", sub), exist_ok=True)
    YOLO(yaml).save(os.path.join(root, "ultralytics", sub, out))

import comfyshelf_inspect as ci  # noqa: E402

image = torch.rand(1, 300, 200, 3)
assert ci.ShelfAsk.INPUT_TYPES()["required"]["model"][0] == ["LLM/tiny-qwen2.5-vl", "LLM/tiny-qwen3-vl"], ci.ShelfAsk.INPUT_TYPES()["required"]["model"]
counted = ci.ShelfCount().count(image, "segm/person.pt", "bbox/hand.pt", "bbox/face.pt", 0.4, "counts")
c = counted["ui"]["inspection"][0]
assert set(c) >= {"checker", "people", "hands", "faces", "boxes"} and isinstance(c["people"], int), c
print("counts:", {k: c[k] for k in ("people", "hands", "faces")})
for name in TINY:
    out = ci.ShelfAsk().ask(image, f"LLM/{name}", "Is anything wrong in this image?", "You are a helpful assistant.", "vision", "cpu", 8, 224, 1280 * 28 * 28)
    a = out["ui"]["inspection"][0]
    assert a["checker"] == "vision" and isinstance(a["text"], str) and out["result"][0] is a, a
    print(f"{name}: answered {len(a['text'])} characters")
skipped = ci.ShelfAsk().ask(image, "LLM/tiny-qwen3-vl", "?", "", "vision", "cpu", 8, 0, 0, only_with_people={"people": 0})
assert skipped["ui"]["inspection"][0]["skipped"], skipped
ci.release()
assert not ci._loaded
print("Inspect's engine nodes work.")
