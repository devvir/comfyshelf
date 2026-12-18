from .._parts import load_image, save, sdxl

SPEC = {
    "title": "Inpaint (SDXL)",
    "purpose": "Draw one part of a picture again.",
    "description": "Load a picture and paint a mask over the part to change: right-click the Load Image node and open the "
                   "mask editor. Describe what should be there in the prompt. Only the masked part is drawn again, and "
                   "the result is blended back into the untouched picture. Raise the denoise to change more.",
    "tags": ["Image", "Inpaint", "SDXL"],
    "vram": 10,
}


def build(b):
    f = sdxl(b, "a red umbrella")
    with b.stage("Picture"):
        img, mask = load_image(b, "Picture to inpaint")
    with b.stage("Inpaint"):
        lat = b.add("VAEEncode", pixels=img, vae=f.vae)
        masked = b.add("SetLatentNoiseMask", samples=lat[0], mask=mask)
        s = b.add("KSampler", model=f.model, positive=f.pos, negative=f.neg, latent_image=masked[0], seed=0, denoise=0.8, **f.sampling)
        out = b.add("VAEDecode", samples=s[0], vae=f.vae)
        img = b.add("ImageCompositeMasked", destination=img, source=out[0], x=0, y=0, resize_source=False, mask=mask)[0]
    save(b, img)
