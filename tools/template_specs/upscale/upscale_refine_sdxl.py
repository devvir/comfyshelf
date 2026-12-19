from .._parts import keep, load_image, model_upscale, redraw, save, sdxl

SPEC = {
    "title": "Upscale 2× with new detail (SDXL)",
    "purpose": "Enlarge a picture and add the detail the larger size can hold.",
    "description": "An upscale model enlarges the picture 2×, then an SDXL checkpoint draws over it at a low denoise. "
                   "The model alone sharpens what is there. The second pass adds texture such as skin pores, fabric and "
                   "hair. Describe the picture in the prompt, and keep the denoise between 0.2 and 0.35 so the picture "
                   "does not change. The VAE works in tiles, so large pictures fit in memory.",
    "tags": ["Image", "Image to Image", "Upscale", "SDXL"],
    "vram": 12,
}


def build(b):
    f = sdxl(b, "highly detailed photograph, sharp focus, fine texture")
    with b.stage("Picture"):
        img, _ = load_image(b, "Picture to upscale")
    with b.stage("Upscale"):
        img = keep(b, model_upscale(b, img, 2), "Upscaled, before new detail")
    with b.stage("Add detail"):
        img = redraw(b, f, img, 0.25, tiled=True, steps=20)
    save(b, img)
