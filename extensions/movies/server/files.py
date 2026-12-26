"""What a movie can be, as files: its type (kinds/: what a comedy or a webcam video asks of a script, for the language
model that writes it) and its look (styles/). A new one is a new file, found by its name:

    ---
    label: Horror
    group: Fiction           # its heading in the list
    order: 70
    words: ...               # said to the video model in every scene, when there is something to say
    ---
    what the writer is told of it

They are the first words of texts their user can change, and add to (words.py)."""
from __future__ import annotations

import functools
import re
from pathlib import Path

from app.extension import TextEntry

HERE = Path(__file__).resolve().parent


@functools.cache
def entries(folder: str) -> list[TextEntry]:
    found = []
    for f in (HERE / folder).glob("*.md"):
        if m := re.match(r"---\n(.*?)\n---\n?(.*)", f.read_text(encoding="utf-8"), re.S):
            said = {k.strip(): v.strip() for k, _, v in (line.partition(":") for line in m[1].splitlines())}
            values = {"words": said.get("words", "")} | ({"text": m[2].strip()} if folder == "kinds" else {})
            found.append((int(said.get("order") or 1000), TextEntry(f.stem, said.get("label") or f.stem, values, said.get("group", ""))))
    return [e for _, e in sorted(found, key=lambda x: (x[0], x[1].label))]
