"""python -m app canvas-check: how faithfully the canvas turns workflows into jobs, measured on your images.

ComfyUI's page saves both in each image: the canvas (workflow) and the job it made from it (prompt). Each
canvas goes through canvas.to_api() and the job that comes out is compared with the page's, input by input.
Wildcards ({a|b}) are random, so a prompt that had them is only compared where it had none."""
from __future__ import annotations

import json
from collections import Counter

from . import canvas, comfymeta, context, db


def _diff(mine: dict, page: dict, wf: dict) -> list[str]:
    wild = {str(n["id"]) for n in wf.get("nodes") or [] if any(isinstance(v, str) and "{" in v for v in (n.get("widgets_values") or []) if not isinstance(n.get("widgets_values"), dict))}
    out = []
    for k in sorted(set(mine) | set(page)):
        if k not in mine or k not in page:
            out.append(f"node {k}: {'only on the page' if k in page else 'only here'}")
            continue
        if mine[k]["class_type"] != page[k]["class_type"]:
            out.append(f"node {k}: {mine[k]['class_type']} vs {page[k]['class_type']}")
            continue
        a, b = mine[k]["inputs"], page[k]["inputs"]
        for name in sorted(set(a) | set(b)):
            x, y = a.get(name), b.get(name)
            if isinstance(x, list) and isinstance(y, list):
                x, y = [str(x[0]), x[1]], [str(y[0]), y[1]]
            if x != y and not (k in wild and isinstance(y, str)):
                out.append(f"{page[k]['class_type']} ({k}) {name}: {x!r} here, {y!r} on the page")
    return out


def check(limit: int = 0) -> int:
    defs = context.comfy_client.object_info(cache_s=0)
    if not defs:
        print("The engine answered no node definitions: is it running?")
        return 1
    rows = db.connect().execute("SELECT id, path FROM images WHERE missing = 0 ORDER BY made_at DESC" + (f" LIMIT {int(limit)}" if limit else "")).fetchall()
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
