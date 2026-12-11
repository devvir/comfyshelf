"""HADM's code, made to run with the packages of today (the Dockerfile runs this once, before building it).

What is changed, and why; nothing changes what the models compute:
- Names newer NumPy and Pillow removed: np.bool, np.int, np.float, np.str, np.object (the builtins they stood for),
  Image.LINEAR and Image.ANTIALIAS (BILINEAR and LANCZOS, the same filters).
- mmcv is not installed: it is only imported for a soft NMS that HADM's settings never use.
- wandb is not installed: it only logs training.
- The model zoo finds its configs next to itself, without pkg_resources (gone from newer setuptools).
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
NAMES = [(r"\bImage\.LINEAR\b", "Image.BILINEAR"), (r"\bImage\.ANTIALIAS\b", "Image.LANCZOS"),
         (r"\bnp\.(bool|int|float|str|object)\b(?![_0-9])", r"\1")]
EXACT = {
    "detectron2/modeling/roi_heads/fast_rcnn.py": [("import mmcv\n", ""), ("from mmcv.ops import soft_nms\n", "soft_nms = None  # mmcv: not installed\n")],
    "detectron2/modeling/test_time_augmentation.py": [("from mmcv.ops import soft_nms\n", "soft_nms = None  # mmcv: not installed\n")],
    "detectron2/utils/events.py": [("import wandb\n", "wandb = None  # training logs only: not installed\n")],
    "detectron2/model_zoo/model_zoo.py": [
        ("import pkg_resources\n", ""),
        ('pkg_resources.resource_filename(\n        "detectron2.model_zoo", os.path.join("configs", config_path)\n    )',
         'os.path.join(os.path.dirname(__file__), "configs", config_path)')],
}
for f in [*root.joinpath("detectron2").rglob("*.py"), *root.joinpath("projects").rglob("*.py")]:
    s = f.read_text()
    t = s
    for pat, to in NAMES:
        t = re.sub(pat, to, t)
    if t != s:
        f.write_text(t)
for rel, swaps in EXACT.items():
    f = root / rel
    s = f.read_text()
    for a, b in swaps:
        if a not in s:
            sys.exit(f"patch.py: {rel} no longer has {a!r}: HADM changed, check what this patch is for")
        s = s.replace(a, b)
    f.write_text(s)
print("HADM patched.")
