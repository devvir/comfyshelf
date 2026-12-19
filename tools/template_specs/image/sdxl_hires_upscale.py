from .._parts import generate, keep, model_upscale, redraw, save, sdxl

SPEC = {
    "title": "Generate, hires pass, upscale (SDXL)",
    "purpose": "A large, detailed SDXL picture in one run.",
    "description": "The picture is made at 1024×1024, the size SDXL was trained on. An upscale model then enlarges it "
                   "1.5×, and SDXL draws it again at a low denoise, which adds real detail at the larger size. A last 2× "
                   "upscale gives the final 3072×3072 picture. Any SDXL checkpoint works. A photo-real one such as "
                   "Juggernaut XL suits photos.",
    "tags": ["Image", "Text to Image", "Upscale", "SDXL"],
    "vram": 10,
}


def build(b):
    f = sdxl(b, "a lighthouse on a rocky cliff at sunset, crashing waves, dramatic clouds, golden light, highly detailed photograph")
    with b.stage("Generate"):
        img = keep(b, generate(b, f, 1024, 1024), "Before hires pass")
    with b.stage("Hires pass"):
        img = redraw(b, f, model_upscale(b, img, 1.5), 0.35, steps=20)
    with b.stage("Upscale"):
        img = model_upscale(b, img, 2)
    save(b, img)
