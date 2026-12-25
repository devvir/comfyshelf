"""Whether a model file is whole, and its content's hash: what the model archive goes by instead of names and sizes.

A .safetensors file says its own length: an 8-byte header size, a JSON header, then the tensors, each with where it
ends. One cut short (a copy or a download that stopped, copied by hand under its full name) is shorter than that:
told from its header alone, a few kilobytes read. A GGUF file is checked the same way when its tensors' table can
be read. Other formats cannot be told: None.

The hash is the file's SHA-256, read whole: kept by whoever asks (the archive keeps it with each file it holds)."""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

from . import hashes, model_header

CHUNK = 16 << 20
_MAX_HEADER = 100 << 20  # a header longer than this is not a safetensors header


def complete(p: Path) -> bool | None:
    """True: whole. False: provably shorter than its own header says. None: cannot tell (another format, a header
    this cannot read, or a file that cannot be opened now): never taken for a damaged file."""
    s = p.suffix.lower()
    try:
        if s in (".safetensors", ".sft"):
            return _safetensors(p)
        if s == ".gguf":
            return _gguf(p)
    except OSError:
        return None
    return None


def _safetensors(p: Path) -> bool | None:
    size = p.stat().st_size
    with p.open("rb") as f:
        head = f.read(8)
        if len(head) < 8:
            return False  # not even the header's size: cut short
        n = struct.unpack("<Q", head)[0]
        if n == 0:
            return False  # zeros where the header goes: space set aside for a copy that never came
        if n > _MAX_HEADER:
            return None  # not a header this knows
        if 8 + n > size:
            return False
        try:  # padded by some tools (spaces, NUL bytes); metadata in odd encodings is not what is checked
            header = json.loads(f.read(n).rstrip(b" \x00").decode("utf-8", "replace"))
            ends = [int(t["data_offsets"][1]) for k, t in header.items() if k != "__metadata__" and isinstance(t, dict) and "data_offsets" in t]
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            return None
    if not ends:
        return None
    return size >= 8 + n + max(ends)


# a GGUF file is whole when it reaches the end of its last tensor (model_header.gguf reads its table)
_GGML_BLOCK = {0: (1, 4), 1: (1, 2), 2: (32, 18), 3: (32, 20), 6: (32, 22), 7: (32, 24), 8: (32, 34), 9: (32, 36),
               10: (256, 84), 11: (256, 110), 12: (256, 144), 13: (256, 176), 14: (256, 210), 15: (256, 292),
               24: (1, 1), 25: (1, 2), 26: (1, 4), 27: (1, 8), 28: (1, 8), 30: (1, 2)}  # ggml type: (block, bytes per block)


def _gguf(p: Path) -> bool | None:
    try:
        with p.open("rb") as f:
            g = model_header.gguf(f)
    except EOFError:
        return False
    except (ValueError, OverflowError):
        return None
    end = 0
    for _name, dims, kind, offset in g.tensors:
        if kind not in _GGML_BLOCK:
            return None  # a type this does not know the size of: cannot tell
        block, nbytes = _GGML_BLOCK[kind]
        end = max(end, offset + math.prod(dims) // block * nbytes)
    return p.stat().st_size >= g.data + end


_seen: dict[str, tuple[int, float, bool | None]] = {}  # path: (size, mtime, whole?): a file read again only once it changed


def complete_now(p: Path, size: int, mtime: float) -> bool | None:
    """complete(p), remembered while the file keeps its size and time (a list of hundreds of files, shown often)."""
    k = str(p)
    was = _seen.get(k)
    if was and was[:2] == (size, mtime):
        return was[2]
    ok = complete(p)
    _seen[k] = (size, mtime, ok)
    return ok


sha256 = hashes.of_file  # (hashes.py: every reports the bytes read)
