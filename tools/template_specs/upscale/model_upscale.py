from .._parts import load_image, model_upscale, save

SPEC = {
    "title": "Upscale 2×, model only",
    "purpose": "Enlarge a picture quickly, without changing it.",
    "description": "An upscale model enlarges the picture 4× and sharpens the edges, then the picture is resized to 2×. "
                   "Nothing is drawn again, so the picture stays as it is. The Upscale Image By node sets the final "
                   "size.",
    "tags": ["Image", "Upscale"],
    "vram": 4,
}


def build(b):
    with b.stage("Picture"):
        img, _ = load_image(b, "Picture to upscale")
    with b.stage("Upscale"):
        img = model_upscale(b, img, 2)
    save(b, img)
