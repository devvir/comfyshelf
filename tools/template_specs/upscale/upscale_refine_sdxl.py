from .._parts import keep, load_image, model_upscale, redraw, save, sdxl

SPEC = {
    "title": "Upscale 2× with new detail (SDXL)",
    "purpose": "Enlarge a picture and add the detail the larger size can hold.",
    "description": "The picture is enlarged 2× with an upscale model, then an SDXL checkpoint draws over it at a low "
                   "denoise. A model upscale alone sharpens what is there; the second pass adds texture such as skin "
                   "pores, fabric and hair. The VAE works in tiles so large pictures fit in memory. Describe the "
                   "picture in the prompt, and keep the denoise low (0.2 to 0.35) so it does not change.",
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
