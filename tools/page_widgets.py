"""Writes app/page_widgets.json: the widgets ComfyUI's page makes for the node types whose widgets come from the
page's own code (3D viewers, a webcam, crop and box editors...) rather than from their definition, as the page
made them in CI (web/scripts/page-jobs.mjs: the *-widgets.json it writes; the log has it, PAGE_WIDGETS).

  python -m tools.page_widgets object_info.json page-jobs-widgets.json
"""
import json
import sys
from pathlib import Path

from app import canvas

OUT = Path(__file__).resolve().parent.parent / "app" / "page_widgets.json"


def main(defs_file: str, widgets_file: str) -> None:
    defs, page = json.load(open(defs_file)), json.load(open(widgets_file))
    canvas.PAGE_WIDGETS.clear()
    table = {}
    for t, ws in sorted(page.items()):
        d = defs.get(t)
        if d is None or not isinstance(ws, list):
            continue
        theirs = [w for w in ws if w["kept"]]
        mine = canvas.widgets(d)
        if [w["name"] for w in mine] != [w["name"] for w in theirs] or any(a["prompt"] != b["sent"] for a, b in zip(mine, theirs)):
            table[t] = [{"name": w["name"], "type": w["type"], "sent": w["sent"]} for w in theirs]
    OUT.write_text(json.dumps(table, indent=1, sort_keys=True) + "\n")
    print(f"{len(table)} node types: {', '.join(table)}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
