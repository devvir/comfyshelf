from .._parts import detail, keep, load_image, save, sdxl

SPEC = {
    "title": "Fix faces and hands (SDXL)",
    "purpose": "Repair the faces and hands of a picture you already have.",
    "description": "Load any picture. Each face and then each hand is found, redrawn larger with an SDXL checkpoint, and "
                   "pasted back; the rest of the picture is not touched. Describe the picture in the prompt so the "
                   "redrawn parts match it.",
    "tags": ["Image", "Image to Image", "Face", "Hands", "SDXL"],
    "vram": 10,
}


def build(b):
    f = sdxl(b, "photo of a person, detailed face, natural skin, well-drawn hands")
    with b.stage("Picture"):
        img, _ = load_image(b, "Picture to fix")
    with b.stage("Fix faces"):
        img = keep(b, detail(b, f, img, "face", 0.4), "Before hands")
    with b.stage("Fix hands"):
        img = detail(b, f, img, "hand", 0.45)
    save(b, img)
