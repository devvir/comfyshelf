"""python -m app canvas-check: how faithfully the canvas turns workflows into jobs, measured on your images.

ComfyUI's page saves both in each image: the canvas (workflow) and the job it made from it (prompt). Each
canvas goes through canvas.to_api() and the job that comes out is compared with the page's, input by input.
Wildcards ({a|b}) are random, so a prompt that had them is only compared where it had none."""
from __future__ import annotations

import json
from collections import Counter

from . import canvas, comfymeta, context, db
from .canvas import diff_jobs as _diff
from .states import IMG


def check(limit: int = 0) -> int:
    defs = context.comfy_client.object_info(cache_s=0)
    if not defs:
        print("The engine answered no node definitions: is it running?")
        return 1
    rows = db.connect().execute(f"SELECT id, path FROM images WHERE missing = {IMG.PRESENT} ORDER BY made_at DESC" + (f" LIMIT {int(limit)}" if limit else "")).fetchall()
    tally, why, examples = Counter(), Counter(), []
    for r in rows:
        try:
            page, raw, _, _ = comfymeta.read_png(r["path"])
        except Exception:
            tally["unreadable"] += 1
            continue
        if not page or not raw:
            tally["no canvas saved"] += 1
            continue
        wf = json.loads(raw)
        try:
            mine = canvas.to_api(wf, defs.get)
        except canvas.CanvasError as e:
            tally["can't convert"] += 1
            why[str(e).split(": ", 1)[-1] if "widget values" in str(e) else str(e)] += 1
            continue
        d = _diff(mine, page, wf)
        if d:
            tally["different"] += 1
            if len(examples) < 10:
                examples.append((r["path"], d[:5]))
        else:
            tally["same"] += 1
    print(f"{len(rows)} images: " + ", ".join(f"{n} {k}" for k, n in tally.most_common()))
    for reason, n in why.most_common(10):
        print(f"  can't convert ({n}): {reason}")
    for path, d in examples:
        print(f"\n{path}")
        for line in d:
            print("  " + line)
    return 0
