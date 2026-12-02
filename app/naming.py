"""Where an image belongs, and what it is called there.

  <sorted>/<model>|<lora>|<lora>/<prompt alias or hash8>/<hash8>|S=<steps>|Z=<seed>|CFG=<cfg>|<sampler>|<scheduler>_00001.png

A prompt alias may have a category, "category/name": its folder is "category/name", inside the category's.

S = steps, Z = seed. Model and LoRA names lose their extension and use their alias when one is set.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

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
