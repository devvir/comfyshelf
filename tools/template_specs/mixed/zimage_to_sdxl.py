from .._parts import detail, generate, keep, model_upscale, redraw, save, sdxl, zimage

SPEC = {
    "title": "Z-Image composition, SDXL finish",
    "purpose": "Z-Image's prompt following with an SDXL finetune's look.",
    "description": "Z-Image Turbo understands long prompts and places people and objects where asked, but its skin and "
                   "textures can look smooth. SDXL finetunes have the textures but follow prompts loosely. Z-Image "
                   "makes the picture, then an SDXL checkpoint draws over it at a low denoise: the layout stays, the "
                   "surface becomes SDXL's. SDXL then repairs faces and hands, and a 1.5× hires pass and a 2× upscale "
                   "finish it. Each model has its own prompt: plain sentences for Z-Image, short phrases for SDXL.",
    "tags": ["Image", "Text to Image", "Image to Image", "Upscale", "Face", "Hands", "Z-Image", "SDXL"],
    "vram": 20,
}


def build(b):
    z = zimage(b, "Two friends laugh at a small cafe table by the window. The woman on the left holds a white coffee cup with both "
                  "hands; the man on the right leans back. Morning light, realistic photograph.", named="Z-Image ")
    x = sdxl(b, "photo, two friends at a cafe, natural window light, detailed skin texture, film grain, sharp focus", named="SDXL ")
    with b.stage("Compose (Z-Image)"):
        img = keep(b, generate(b, z, 1024, 1024, latent="EmptySD3LatentImage"), "Z-Image composition")
    with b.stage("Restyle (SDXL)"):
        img = keep(b, redraw(b, x, img, 0.3), "Before faces")
    with b.stage("Fix faces"):
        img = keep(b, detail(b, x, img, "face", 0.4), "Before hands")
    with b.stage("Fix hands"):
        img = keep(b, detail(b, x, img, "hand", 0.45), "Before hires pass")
    with b.stage("Hires pass"):
        img = redraw(b, x, model_upscale(b, img, 1.5), 0.25, tiled=True, steps=20)
    with b.stage("Upscale"):
        img = model_upscale(b, img, 2)
    save(b, img)
