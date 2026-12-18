from .._parts import generate, keep, model_upscale, redraw, save, sdxl

SPEC = {
    "title": "SDXL: generate, hires pass, upscale",
    "purpose": "A large, detailed SDXL image in one run.",
    "description": "Generates at 1024×1024, the size SDXL was trained on. The picture is then enlarged 1.5× with an "
                   "upscale model and drawn again at a low denoise, which adds real detail at the larger size. A last "
                   "2× upscale with the model gives the final 3072×3072 image. Use any SDXL checkpoint: a photo-real "
                   "finetune such as Juggernaut XL suits photos.",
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
