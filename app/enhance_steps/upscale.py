"""Upscale: the upscale model and a resize, no sampling. Not part of Everything: offered after any enhancement."""
from .. import pipeline, prefs
from . import Step, _upscalers


def _apply(g, parts, img, size, o, nodes):
    return pipeline.resize(g, img, size, float(o["scale"]), o.get("upscaler") or None)


STEP = Step("upscale", "Upscale", 50, defaults=lambda p: {"scale": p.upscale.scale, "upscaler": p.upscale.model},
            check=_upscalers.check, choose=_upscalers.choose, apply=_apply, in_all=False, shown=lambda: {"scales": list(prefs.UPSCALES)})
