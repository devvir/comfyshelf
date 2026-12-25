"""What a model file says of itself before its weights: each tensor's name and shape, and the notes its maker put in.
A few kilobytes to a few megabytes at the start of a .safetensors or GGUF file; the weights are never read."""
from __future__ import annotations

import json
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

MOST = 200 << 20  # a header longer than this is not a header
SAFETENSORS = (".safetensors", ".sft")


@dataclass(frozen=True)
class Header:
    shapes: dict[str, tuple[int, ...]]                        # each tensor's
    notes: dict[str, str] = field(default_factory=dict)       # what its maker wrote (modelspec.architecture...)


@dataclass(frozen=True)
class Gguf:
    notes: dict[str, object]                                  # numbers, words, and short lists of numbers
    tensors: list[tuple[str, list[int], int, int]]            # name, dimensions as the file has them (the last first), type, where it starts in the data
    data: int                                                 # where the data starts


def read(p: Path, name: str | None = None) -> Header | None:
    """None: another format, or a file that cannot be read. name: the file's name, when p is its .part."""
    ext = Path(name or p.name).suffix.lower()
    try:
        with p.open("rb") as f:
            if ext in SAFETENSORS:
                return _safetensors(f)
            if ext == ".gguf":
                g = gguf(f)
                shaped = "comfy.gguf.orig_shape."  # a tensor of more dimensions than the format takes: its own shape is noted
                return Header({n: tuple(g.notes.get(shaped + n) or reversed(d)) for n, d, _t, _o in g.tensors},  # type: ignore[arg-type]
                              {k: v for k, v in g.notes.items() if isinstance(v, str)})
    except (OSError, ValueError, TypeError, KeyError, AttributeError, EOFError, OverflowError):
        return None
    return None


def _safetensors(f: BinaryIO) -> Header | None:
    n = int.from_bytes(f.read(8), "little")
    if not 0 < n < MOST:
        return None
    said = json.loads(f.read(n).rstrip(b" \x00").decode("utf-8", "replace"))
    notes = said.pop("__metadata__", None) or {}
    return Header({k: tuple(t["shape"]) for k, t in said.items()}, {k: v for k, v in notes.items() if isinstance(v, str)})


# GGUF (llama.cpp's format, v2 and v3): a header, key-value pairs, then a table of tensors with their offsets in the
# data part, which starts aligned after the table
_FIXED = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}  # value types of fixed size


def gguf(f: BinaryIO) -> Gguf:
    """EOFError: cut short, or not one. ValueError: a version or value this does not know."""
    def take(n: int) -> bytes:
        b = f.read(n)
        if len(b) < n:
            raise EOFError
        return b

    def u(fmt: str):
        return struct.unpack("<" + fmt, take(struct.calcsize("<" + fmt)))[0]

    def words() -> str:
        n = u("Q")
        if n > MOST:
            raise EOFError
        return take(n).decode("utf-8", "replace")

    def value(t: int):
        if t == 8:
            return words()
        if t in _FIXED:
            return u(_FIXED[t])
        if t != 9:
            raise ValueError(t)
        inner, n = u("I"), u("Q")
        if inner in _FIXED:
            size = struct.calcsize("<" + _FIXED[inner])
            if n <= 16:
                return [u(_FIXED[inner]) for _ in range(n)]
            f.seek(size * n, 1)  # a tokenizer's scores: not kept
            return None
        for _ in range(n):
            value(inner)
        return None

    if take(4) != b"GGUF":
        raise EOFError
    if (version := u("I")) < 2:
        raise ValueError(version)
    count, kvs = u("Q"), u("Q")
    notes = {}
    for _ in range(kvs):
        key = words()
        notes[key] = value(u("I"))
    tensors = []
    for _ in range(count):
        name = words()
        dims = [u("Q") for _ in range(u("I"))]
        tensors.append((name, dims, u("I"), u("Q")))
    align = notes.get("general.alignment")
    align = align if isinstance(align, int) and align > 0 else 32
    return Gguf(notes, tensors, -(-f.tell() // align) * align)
