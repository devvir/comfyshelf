from .._parts import inpaint, load_image, save, sdxl

SPEC = {
    "title": "Outpaint (SDXL)",
    "purpose": "Make a picture wider or taller by drawing what lies beyond its edges.",
    "description": "The picture is resized to about one megapixel and given empty borders. The Borders node sets how many "
                   "pixels to add on each side. SDXL draws the new parts to match the picture, guided by the prompt, and the "
                   "original part stays exactly as it was. Describe the whole scene in the prompt, including what the new "
                   "parts should show.",
    "tags": ["Image", "Outpaint", "SDXL"],
    "vram": 10,
}


def build(b):
    f = sdxl(b, "a wide mountain valley at sunrise, a river winding through pine forests, mist, highly detailed photograph")
    with b.stage("Picture"):
        img, _ = load_image(b, "Picture to extend")
        img = b.add("ImageScaleToTotalPixels", title="About 1 megapixel", image=img, upscale_method="lanczos", megapixels=1.0, resolution_steps=8)[0]
        pad = b.add("ImagePadForOutpaint", title="Borders", image=img, left=256, top=0, right=256, bottom=0, feathering=40)
    with b.stage("Outpaint"):
        img = inpaint(b, f, pad[0], pad[1], 1.0, grow=0, blur=8)
    save(b, img)
