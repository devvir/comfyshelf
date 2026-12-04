"""How faithfully app/canvas.py turns workflow files into jobs, against ComfyUI's own page: each workflow (as the
page saved it after loading, so both read the same file) through canvas.to_api(), compared with the job the page
made from it (web/scripts/page-jobs.mjs).

  python -m tools.conformance object_info.json page-jobs.json [--detail N]
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter

from app import canvas
from app.canvas import diff_jobs as _diff


def main(defs_file: str, jobs_file: str, detail: int = 40) -> int:
    defs = json.load(open(defs_file))
    jobs = json.load(open(jobs_file))
    tally, why, shown = Counter(), Counter(), 0
    as_saved = Counter()  # the file as it was (before the page's loading fixed it up)
    for name, r in sorted(jobs.items()):
        if "error" in r:
            tally["the page failed"] += 1
            continue
        wf, page = r["workflow"], r["output"]
        try:
            as_saved["same" if not _diff(canvas.to_api(r["original"], defs.get, random.Random(0)), page, r["original"]) else "different"] += 1
        except canvas.CanvasError:
            as_saved["refused"] += 1
        try:
            mine = canvas.to_api(wf, defs.get, random.Random(0))
        except canvas.CanvasError as e:
            msg = str(e)
            tally["refused here"] += 1
            why[msg.split(": ", 1)[-1] if "widget values" in msg else msg.split(" (")[0]] += 1
            if shown < detail:
                print(f"REFUSED {name}: {msg}")
                shown += 1
            continue
        d = _diff(mine, page, wf)
        tally["different" if d else "same"] += 1
        if d and shown < detail:
            print(f"DIFFERENT {name}:\n  " + "\n  ".join(d[:8]))
            shown += 1
    widgets_file = jobs_file.removesuffix(".json") + "-widgets.json"
    try:
        page_widgets = json.load(open(widgets_file))
    except OSError:
        page_widgets = {}
    if page_widgets:
        wrong = []
        for t, ws in sorted(page_widgets.items()):
            d = defs.get(t)
            if d is None or not isinstance(ws, list):
                continue
            theirs = [w["name"] for w in ws if w["kept"]]
            mine = [w["name"] for w in canvas.widgets(d)]
            if theirs != mine:
                wrong.append((t, mine, theirs, [w for w in ws if w["kept"]]))
        print(f"\nwidgets: {len(page_widgets)} node types on the page, {len(wrong)} laid out differently here")
        for t, mine, theirs, ws in wrong[:detail * 3]:
            print(f"  {t}: here {mine}\n  {' ' * len(t)}  page {theirs} {[w['type'] for w in ws]}")
    print("\n" + ", ".join(f"{k}: {v}" for k, v in tally.most_common()))
    print("as saved: " + ", ".join(f"{k}: {v}" for k, v in as_saved.most_common()))
    for k, v in why.most_common(25):
        print(f"  refused ×{v}: {k}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    n = int(a[a.index("--detail") + 1]) if "--detail" in a else 40
    sys.exit(main(a[0], a[1], n))
