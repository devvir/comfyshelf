"""What every site of the Explorer shares: the Site record, and what is in the models folder already."""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass
class Site:
    id: str
    label: str
    browse: Callable[..., dict]
    model: Callable[..., dict]
    examples: Callable[..., list] | None = None
    types: list[tuple[str, str]] = field(default_factory=list)    # (value, label): kinds of model to filter by
    sorts: list[tuple[str, str]] = field(default_factory=list)
    periods: list[tuple[str, str]] = field(default_factory=list)
    bases: Callable[[], list[str]] | None = None                 # the base models to filter by, asked of the site
    hosts: Callable[[bool], tuple[str, ...]] = lambda adult: ()  # where its downloads come from
    rank: int = 50
    identify: Callable[[], dict] | None = None                    # it knows the models here by asking a site: starts that (root's to start)
    progress: Callable[[], dict] | None = None                    # and how far that is
    picture: Callable[[str], str | None] | None = None            # a model's picture, for a card whose page of models did not say
    details: Callable[..., dict | None] | None = None             # one picture by its number, with how it was generated (asked when a list left that out)


# ---------------------------------------------------------------- what is in the models folder already
_have: tuple[float, dict[str, str]] = (0.0, {})


def installed() -> dict[str, str]:
    """File name (lower case) -> its folder in a main model folder, looked up at most every 20 seconds."""
    global _have
    from .. import manager
    if time.time() - _have[0] > 20:
        found: dict[str, str] = {}
        for root in reversed(manager._roots()):  # a file in two mains: the first one's folder
            for p in root.rglob("*") if root.is_dir() else []:
                if p.is_file() and p.suffix.lower() in (".safetensors", ".sft", ".ckpt", ".pt", ".pth", ".gguf", ".onnx", ".bin"):
                    found[p.name.lower()] = str(p.parent.relative_to(root))
        _have = (time.time(), found)
    return _have[1]


def mark(files: list[dict]) -> list[dict]:
    have = installed()
    for f in files:
        f["installed"] = have.get((f.get("name") or "").lower())
    return files
