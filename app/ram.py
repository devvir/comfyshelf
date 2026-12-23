"""What a job takes of the machine's memory, worked out from its model files before it has ever run. An estimate:
what an engine's process was measured to hold while running a job with the same models replaces it (jobqueue).

How ComfyUI holds a model file, on a card where it loads models whole (notes/wan-review.md, section 7, read from
ComfyUI 0.47.2's source):

- A file in a quantized layout (ComfyUI's scaled fp8, a GGUF file) is read through the system's file cache. Every
  engine that reads it shares those pages and the system takes them back when memory is short: nothing of the
  engine's own.
- Any other file (plain fp8, fp16, a checkpoint) is copied into the engine's own memory. With a LoRA applied the copy
  stays for as long as the model is on the card, and a model that leaves the card comes back into memory. A workflow
  with two diffusion models (Wan's high and low noise) holds both.
- A text encoder leaves the card when the diffusion model needs the room, and is the engine's own from then on,
  whatever its layout.

So: the engine's process with nothing loaded, the files that are copied, and the text encoders. The largest term a
job has is one a file's header says: two files of the same model can differ by tens of gigabytes."""
from __future__ import annotations

import json
import struct
from pathlib import Path

GB = 2 ** 30
IDLE = 3 * GB          # an engine's process with nothing loaded (measured figures replace the whole estimate)
WORK = 1 * GB          # the pictures or frames a job holds while it works
TEXT = ("text_encoders", "clip")  # the folders of text encoders
HEADER_AT_MOST = 64 << 20
_mapped: dict[tuple, bool] = {}


def mapped(path: Path) -> bool:
    """Is this file read through the system's cache, not copied into the engine's memory? A GGUF file, or a
    safetensors file in a quantized layout (its header has scale values or a quantization mark). From the header."""
    if path.suffix.lower() == ".gguf":
        return True
    try:
        st = path.stat()
        key = (str(path), st.st_size, st.st_mtime_ns)
        if key not in _mapped:
            with open(path, "rb") as f:
                n = struct.unpack("<Q", f.read(8))[0]
                head = json.loads(f.read(n)) if 0 < n <= HEADER_AT_MOST else {}
            if len(_mapped) > 500:
                _mapped.clear()
            _mapped[key] = any(k == "scaled_fp8" or k.endswith(("scale_weight", "scale_input", ".comfy_quant")) for k in head)
        return _mapped[key]
    except (OSError, ValueError, struct.error):
        return False


def estimate(files: list[Path | None]) -> int | None:
    """The memory an engine's process holds while running a job that loads these files; None when one of them is not
    found (nothing is said of a job whose files are not known)."""
    if not files or any(f is None for f in files):
        return None
    own = sum(f.stat().st_size for f in files if f.parent.name in TEXT or any(p.name in TEXT for p in f.parents) or not mapped(f))
    return IDLE + WORK + own
