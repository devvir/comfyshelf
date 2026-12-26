"""What a movie can be, as files: its type (kinds/: what a comedy or a webcam video asks of a script, for the language
model that writes it) and its look (styles/). A new one is a new file, found by its name:

    ---
    label: Horror
    group: Fiction           # its heading in the list
    order: 70
    words: ...               # said to the video model in every scene, when there is something to say
    ---
    what the writer is told of it
"""
from __future__ import annotations

import functools
import re
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Guide:
    id: str
    label: str
    group: str
    order: int
    words: str
    text: str


def _read(f: Path) -> Guide | None:
    m = re.match(r"---\n(.*?)\n---\n?(.*)", f.read_text(encoding="utf-8"), re.S)
    if not m:
        return None
    said = {k.strip(): v.strip() for k, _, v in (line.partition(":") for line in m[1].splitlines())}
    return Guide(f.stem, said.get("label") or f.stem, said.get("group", ""), int(said.get("order") or 1000), said.get("words", ""), m[2].strip())


@functools.cache
def _all(folder: str) -> dict[str, Guide]:
    found = [g for f in (HERE / folder).glob("*.md") if (g := _read(f))]
    return {g.id: g for g in sorted(found, key=lambda g: (g.order, g.label))}


def kinds() -> dict[str, Guide]:
    return _all("kinds")


def styles() -> dict[str, Guide]:
    return _all("styles")


def words(brief: dict) -> str:
    """What the movie's type and look say in every scene."""
    kind = kinds().get(brief.get("kind") or "")
    style = brief.get("style_text", "") if brief.get("style") == "custom" else (g.words if (g := styles().get(brief.get("style") or "")) else "")
    return " ".join(x.strip() for x in (kind.words if kind else "", style) if x.strip())
