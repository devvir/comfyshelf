from .._parts import generate, keep, model_upscale, redraw, save, zimage

SPEC = {
    "title": "Generate, hires pass, upscale (Z-Image)",
    "purpose": "A large Z-Image Turbo picture in one run, fast.",
    "description": "Z-Image Turbo follows long, plain-English prompts closely and needs only 8 steps. The picture is "
                   "made at 1024×1024. An upscale model then enlarges it 1.5×, and Z-Image draws it again at a low "
                   "denoise for detail. A last 2× upscale gives the final 3072×3072 picture.",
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
