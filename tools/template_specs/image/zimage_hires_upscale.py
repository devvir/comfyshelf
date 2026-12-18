from .._parts import generate, keep, model_upscale, redraw, save, zimage

SPEC = {
    "title": "Z-Image: generate, hires pass, upscale",
    "purpose": "A large Z-Image Turbo picture in one run, fast.",
    "description": "Z-Image Turbo follows long, plain-English prompts closely and needs only 8 steps. It generates at "
                   "1024×1024. The picture is then enlarged 1.5× with an upscale model and drawn again at a low "
                   "denoise for detail. A last 2× upscale gives the final 3072×3072 image.",
    "tags": ["Image", "Text to Image", "Upscale", "Z-Image"],
    "vram": 16,
}


def build(b):
    f = zimage(b, "A lighthouse on a rocky cliff at sunset. Waves crash against the rocks below and dramatic clouds glow orange. "
                  "Realistic photograph, golden light, fine detail.")
    with b.stage("Generate"):
        img = keep(b, generate(b, f, 1024, 1024, latent="EmptySD3LatentImage"), "Before hires pass")
    with b.stage("Hires pass"):
        img = redraw(b, f, model_upscale(b, img, 1.5), 0.3)
    with b.stage("Upscale"):
        img = model_upscale(b, img, 2)
    save(b, img)
