"""A diffusion model kept at 8 bits stays at 8 bits when it is loaded.

A file whose weights are plain 8-bit floats (fp8_e4m3fn, with none of the scale values of ComfyUI's own "scaled"
layout) is loaded by Load Diffusion Model at "default" as the engine's device prefers. On some devices (Intel's
cards) that is 16 bits: a 13 GB model takes 27 GB, and a workflow with two of them (Wan's high and low noise) more
than the machine's memory. Asked for as fp8_e4m3fn it is held as the file has it, and worked out at 16 bits layer
by layer, as on any other card. So a job's loaders left at "default" for such a file are set to fp8_e4m3fn in what
the engine is handed (the job as queued is not changed)."""
from __future__ import annotations

import json
import struct
from pathlib import Path

FOLDERS = ("diffusion_models", "unet")  # where Load Diffusion Model reads from
HEADER_AT_MOST = 64 << 20
_plain: dict[tuple, bool] = {}  # (path, size, mtime) -> the file is plain fp8


def plain_fp8(path: Path) -> bool:
    """The file's weights are 8-bit floats, by bytes, and it has no scale values (ComfyUI's scaled fp8 loads as it
    is). Read from the file's header alone."""
    try:
        st = path.stat()
        key = (str(path), st.st_size, st.st_mtime_ns)
        if key not in _plain:
            with open(path, "rb") as f:
                n = struct.unpack("<Q", f.read(8))[0]
                head = json.loads(f.read(n)) if 0 < n <= HEADER_AT_MOST else {}
            by: dict[str, int] = {}
            scaled = False
            for k, v in head.items():
                if k == "__metadata__" or not isinstance(v, dict):
                    continue
                a, b = v.get("data_offsets") or (0, 0)
                by[v.get("dtype", "")] = by.get(v.get("dtype", ""), 0) + (b - a)
                scaled = scaled or k.endswith(("scale_weight", "scale_input")) or k == "scaled_fp8"
            if len(_plain) > 500:
                _plain.clear()
            _plain[key] = not scaled and by.get("F8_E4M3", 0) > 0.9 * max(1, sum(by.values()))
        return _plain[key]
    except (OSError, ValueError, struct.error):
        return False


def keep(graph: dict, models_dir: Path | None) -> list[str]:
    """The graph's Load Diffusion Model nodes left at "default" whose file is plain fp8: set to fp8_e4m3fn. The files
    it was done for."""
    done = []
    if not models_dir:
        return done
    for n in graph.values():
        if not isinstance(n, dict) or n.get("class_type") != "UNETLoader":
            continue
        ins = n.get("inputs") or {}
        name = ins.get("unet_name")
        if ins.get("weight_dtype", "default") != "default" or not isinstance(name, str):
            continue
        path = next((p for p in (Path(models_dir) / d / name for d in FOLDERS) if p.is_file()), None)
        if path and plain_fp8(path):
            ins["weight_dtype"] = "fp8_e4m3fn"
            done.append(name)
    return done
