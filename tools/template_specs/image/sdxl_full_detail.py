from .._parts import detail, generate, keep, model_upscale, redraw, save, sdxl

SPEC = {
    "title": "People with faces and hands fixed (SDXL)",
    "purpose": "SDXL pictures of people, with faces and hands repaired.",
    "description": "The usual SDXL chain for people. The picture is made at 1024×1024 and a hires pass at 1.5× adds "
                   "detail. Then each face and each hand is drawn again larger and pasted back, which fixes the small "
                   "faces and broken fingers SDXL often makes. A last 2× upscale gives the final picture.",
    "tags": ["Image", "Text to Image", "Upscale", "Face", "Hands", "SDXL"],
    "vram": 12,
}


def build(b):
    f = sdxl(b, "photo of two friends laughing at a cafe table, holding coffee cups, natural window light, 50mm, detailed skin, sharp focus")
    with b.stage("Generate"):
        img = keep(b, generate(b, f, 1024, 1024), "Before hires pass")
    with b.stage("Hires pass"):
        img = keep(b, redraw(b, f, model_upscale(b, img, 1.5), 0.35, steps=20), "Before faces")
    with b.stage("Fix faces"):
        img = keep(b, detail(b, f, img, "face", 0.4), "Before hands")
    with b.stage("Fix hands"):
        img = detail(b, f, img, "hand", 0.45)
    with b.stage("Upscale"):
        img = model_upscale(b, img, 2)
    save(b, img)
