"""Where an image belongs, and what it is called there.

  <sorted>/<model>|<lora>|<lora>/<prompt alias or hash8>/<hash8>|S=<steps>|Z=<seed>|CFG=<cfg>|<sampler>|<scheduler>_00001.png

A prompt alias may have a category, "category/name": its folder is "category/name", inside the category's.

S = steps, Z = seed. Model and LoRA names lose their extension and use their alias when one is set.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import kinds, media

SHORT = 8
_BAD = re.compile(r'[/\\\x00-\x1f]')


def safe(part: str) -> str:
    """Make a string usable as one path component (no slashes, no control chars, no leading dot)."""
    s = _BAD.sub("_", str(part)).strip()
    s = s.lstrip(".") or "_"
    return s[:120]


def clean_alias(alias: str) -> str | None:
    """A prompt alias: "category" or "category/name" (one level): the bare category is its main name.
    ' Portrait / red dress ' -> 'Portrait/red dress', 'outdoors/' -> 'outdoors'; a further "/" becomes "-"; nothing -> None."""
    cat, _, name = alias.partition("/")
    parts = [safe(p) for p in (cat, name.replace("/", "-")) if p.strip()]
    return "/".join(parts) or None


def category(alias: str | None) -> str | None:
    """Every alias is in a category: "outdoors/park" and "outdoors" in "outdoors"."""
    return alias.partition("/")[0] if alias else None


def fmt_num(x) -> str:
    if x is None:
        return "NA"
    if isinstance(x, float):
        return f"{x:g}"
    return str(x)


def model_folder(row, aliases: dict) -> str:
    model = row["model"] or "unknown-model"
    parts = [aliases.get(("model", model), model)]
    for l in json.loads(row["loras_json"] or "[]"):
        parts.append(aliases.get(("lora", l["short"]), l["short"]))
    return safe("|".join(parts))


def prompt_folder(row, prompt_aliases: dict) -> str:
    h = row["prompt_hash"] or ""
    a = prompt_aliases.get(h)
    return "/".join(safe(p) for p in a.split("/")) if a else safe(h[:SHORT] or "no-prompt")  # "category/name": a folder in a folder


def base_name(row) -> str:
    """File name without the _00001 counter and extension."""
    parts = [
        (row["prompt_hash"] or "noprompt")[:SHORT],
        f"S={fmt_num(row['steps'])}",
        f"Z={fmt_num(row['seed'])}",
        f"CFG={fmt_num(row['cfg'])}",
        row["sampler"] or "NA",
        row["scheduler"] or "NA",
    ]
    return safe("|".join(parts))


def target_dir(row, sorted_dir: Path, aliases: dict, prompt_aliases: dict) -> Path:
    return sorted_dir / model_folder(row, aliases) / prompt_folder(row, prompt_aliases)


def is_named(path: Path, base: str) -> bool:
    """True when the file already carries this base name plus a counter."""
    ext = path.suffix
    return re.fullmatch(re.escape(base) + r"_\d{5}" + re.escape(ext), path.name) is not None


def next_free(directory: Path, base: str, ext: str, taken: set[str]) -> Path:
    """Next base_NNNNN.ext not on disk and not already planned in this run."""
    pat = re.compile(re.escape(base) + r"_(\d{5})" + re.escape(ext) + "$")
    nums = [0]
    if directory.is_dir():
        nums += [int(m.group(1)) for f in directory.iterdir() if (m := pat.match(f.name))]
    nums += [int(m.group(1)) for t in taken if (m := pat.match(Path(t).name)) and Path(t).parent == directory]
    return directory / f"{base}_{max(nums) + 1:05d}{ext}"


# ---------------------------------------------------------------- where an image lives: output/<kind>/<collection>/<hash>.<ext>
KINDS = {"videos": (*media.VIDEO_EXT, ".gif"), "3d": (".glb", ".gltf", ".obj", ".ply", ".fbx")}  # (an animated GIF is filed with the videos, shown as a picture)
HASH_LEN = 16


def kind(path: Path) -> str:
    ext = path.suffix.lower()
    mine = kinds.of(path)  # a kind an extension added is filed under its own name
    if mine is not None and mine.owner:
        return mine.id
    return next((k for k, exts in KINDS.items() if ext in exts), "images")


def folders() -> tuple[str, ...]:
    """Every folder files are filed under, by kind: those a file already in one of them need not be moved from."""
    return tuple(dict.fromkeys(("images", *KINDS, *(k.id for k in kinds.all() if k.owner))))


def place(root: Path, path: Path, collection: str | None) -> Path:
    """The folder an image goes in: its kind, then its collection's folders ("outdoors/oldtown": two)."""
    parts = [safe(p) for p in (collection or "default").split("/") if p.strip()] or ["default"]
    return root.joinpath(kind(path), *parts)


def file_name(sha: str, ext: str, n: int = 1) -> str:
    """Its content's hash; another file with the same 16 characters (never yet) takes -2, -3..."""
    return f"{sha[:HASH_LEN]}{'' if n == 1 else f'-{n}'}{ext.lower()}"


def in_place(path: Path, folder: Path, sha: str) -> bool:
    return path.parent == folder and re.fullmatch(re.escape(sha[:HASH_LEN]) + r"(-\d+)?" + re.escape(path.suffix), path.name) is not None
