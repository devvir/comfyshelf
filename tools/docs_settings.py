"""The settings tables of docs/guide/settings.md, written from app/prefs.py: each setting's label, default and tip.
One source, so the page cannot drift from the app. Run after changing a setting:

    python -m tools.docs_settings

tests/test_docs.py fails when the page is not what this would write."""
from __future__ import annotations

import pathlib
import re

from app import prefs

PAGE = pathlib.Path(__file__).resolve().parent.parent / "docs/guide/settings.md"
BEGIN, END = "<!-- settings: written by tools/docs_settings.py -->", "<!-- settings: end -->"
# a number's unit, when its hint names one ("seconds", "failures in a row"); other hints are notes, not units
UNIT = re.compile(r"^(seconds|minutes|hours|days|jobs|times|images|GB|MB|steps|frames|failures in a row)$")


def _hint(f) -> tuple[str, dict[str, str]]:
    """A field's hint as a unit and what special values mean: "GB, 0 = no limit" is ("GB", {"0": "No limit"})."""
    unit, means = "", {}
    for part in re.split(r"[,;]\s*", f.description or ""):
        m = re.match(r"^(0|empty)\s*[:=]\s*(.+)$", part)
        if m:
            means["" if m.group(1) == "empty" else "0"] = m.group(2)[:1].upper() + m.group(2)[1:]
        elif not unit and UNIT.match(part):
            unit = part
    return unit, means


def _default(path: str, f) -> str:
    x, v = f.json_schema_extra, prefs.default(path)
    labels = {str(o[0]): o[1] for o in x["options"] if isinstance(o, list) and len(o) == 2}
    unit, means = _hint(f)
    if x["kind"] == "secret":
        return "None"
    if isinstance(v, bool):
        return "On" if v else "Off"
    if x["kind"] == "video_menu":
        return "Every family, then Custom"
    if isinstance(v, list):
        if v and all(isinstance(i, dict) for i in v):
            return f"{len(v)} entries"
        return ", ".join(labels.get(str(i), str(i)) for i in v) or "None"
    if v in (None, ""):
        return labels.get("", means.get("", "Automatic" if x["kind"] in ("checkpoint", "sampler", "scheduler", "upscaler", "float", "int") else "None"))
    if x["kind"] in ("int", "float") and str(v) in ("0", "0.0") and "0" in means:
        return means["0"]
    s = labels.get(str(v), str(v))
    if unit and str(v) == "1" and unit.endswith("s") and " " not in unit:
        unit = unit[:-1]
    return f"{s} {unit}" if x["kind"] in ("int", "float") and unit else s


def tables() -> str:
    out, page, sec = [], None, None
    for path, (pcls, sf, _n, f) in prefs.FIELDS.items():
        if pcls.model_config["json_schema_extra"]["place"] not in ("settings", "tools"):
            continue  # set in a window of its own, which has a page of the guide (Shortcuts)
        if pcls.model_config["title"] != page:
            page, sec = pcls.model_config["title"], None
            where = "Tools" if pcls.model_config["json_schema_extra"]["place"] == "tools" else "Settings"
            out += ["", f"### {page}", "", f"In {where}, {page}."]
        if sf.title != sec:
            sec = sf.title
            out += ["", f"**{sec}**", ""] if sec else [""]
            out += ["| Setting | Default | What it does |", "|---|---|---|"]
        tip = f.json_schema_extra.get("tip", "").replace("|", "\\|")
        out.append(f"| {f.title} | {_default(path, f)} | {tip} |")
    return "\n".join(out).strip()


def written() -> str:
    text = PAGE.read_text()
    a, b = text.index(BEGIN) + len(BEGIN), text.index(END)
    return text[:a] + "\n\n" + tables() + "\n\n" + text[b:]


if __name__ == "__main__":
    PAGE.write_text(written())
    print(f"wrote {PAGE}")
