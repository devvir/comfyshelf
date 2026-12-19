from .._parts import inpaint, load_image, save, sdxl

SPEC = {
    "title": "Inpaint (SDXL)",
    "purpose": "Draw one part of a picture again.",
    "description": "Load a picture, then right-click the Load Image node and open the mask editor to paint over the part "
                   "to change. Describe what should be there in the prompt. Only the painted part is drawn again, with "
                   "soft edges, and the rest of the picture stays exactly as it was. A higher denoise changes the "
                   "painted part more.",
    "tags": ["Image", "Inpaint", "SDXL"],
    "vram": 10,
}


def build(b):
    f = sdxl(b, "a red umbrella")
    with b.stage("Picture"):
        img, mask = load_image(b, "Picture to inpaint")
    with b.stage("Inpaint"):
        img = inpaint(b, f, img, mask, 0.85)
    save(b, img)
