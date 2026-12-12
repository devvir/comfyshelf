"""Textures: the image resized (an upscale model, else a plain resize; 1×: as it is), then a low-denoise pass over
the whole of it. Built-in nodes only."""
from .. import pipeline, prefs
from . import Step, _upscalers


def _apply(g, parts, img, size, o, nodes):
    img, size = pipeline.resize(g, img, size, float(o["scale"]), o.get("upscaler"))
    return pipeline.img2img(g, parts, img, {**parts.sampling, "denoise": float(o["denoise"])}, o.get("add", "")), size


STEP = Step("textures", "Textures", 40, defaults=lambda p: {"denoise": p.textures.denoise, "add": p.textures.add, "scale": p.textures.scale},
            check=_upscalers.check, choose=_upscalers.choose, apply=_apply, shown=lambda: {"scales": list(prefs.SCALES)})
