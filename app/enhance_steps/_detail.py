"""Detail steps: what a detector finds (faces, hands, people) is redrawn larger, each one, and pasted back
(FaceDetailer, from the Impact Pack; the detectors from the Impact Subpack)."""
from __future__ import annotations

from .. import comfymeta, pipeline
from . import Step

IMPACT = {"name": "ComfyUI Impact Pack", "url": "https://github.com/ltdrdata/ComfyUI-Impact-Pack", "where": "custom_nodes"}
SUBPACK = {"name": "ComfyUI Impact Subpack", "url": "https://github.com/ltdrdata/ComfyUI-Impact-Subpack", "where": "custom_nodes"}


def detail(id: str, label: str, order: int, word: str, best: str, model: dict, optional_in_all: bool = False) -> Step:
    """word: what its detectors' file names carry; best: the one to prefer; model: the one to offer when there is none."""

    def detectors(client) -> list[str]:
        names = [f for f in client.combo("UltralyticsDetectorProvider", "model_name", 0) if word in f.lower()]
        return sorted(names, key=lambda f: (f != best, comfymeta.natural(f)))

    def check(client) -> dict:  # read fresh: what was missing may have just been installed
        missing = [p for p, node in ((IMPACT, "FaceDetailer"), (SUBPACK, "UltralyticsDetectorProvider")) if client.node(node, 0) is None]
        dets = detectors(client) if SUBPACK not in missing else []
        if not dets:
            missing.append(model)
        return {"missing": missing, "detectors": dets}

    def choose(o: dict, have: dict) -> bool:
        dets = have["detectors"]
        if not dets:
            return False
        o["detector"] = o.get("detector") if o.get("detector") in dets else dets[0]
        return True

    def apply(g, parts, img, size, o, nodes):
        if not o.get("detector"):
            return img, size  # none for it: left out
        sampling = {**parts.sampling, "denoise": float(o["denoise"])}
        return pipeline.face(g, parts, img, sampling, o.get("add", ""), o["detector"], (nodes or {}).get("FaceDetailer")), size

    return Step(id, label, order, defaults=lambda p: {"denoise": getattr(p, id).denoise, "add": getattr(p, id).add},
                check=check, choose=choose, apply=apply, optional_in_all=optional_in_all, nodes=("FaceDetailer",))
