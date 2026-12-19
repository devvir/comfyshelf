from .._parts import load_image, redraw, save, sdxl

SPEC = {
    "title": "Image to image (SDXL)",
    "purpose": "Draw a new picture over one you have.",
    "description": "The picture is resized to about one megapixel, the size SDXL works best at, and drawn again from your "
                   "prompt. The denoise sets how much changes. At 0.3 only the surface changes, at 0.6 the subject and "
                   "colours can change, and near 1.0 only the rough layout stays.",
    "tags": ["Image", "Image to Image", "SDXL"],
    "vram": 8,
}


def build(b):
    f = sdxl(b, "oil painting of a harbour at dawn, thick brush strokes, warm light")
    with b.stage("Picture"):
        img, _ = load_image(b, "Picture to redraw")
        img = b.add("ImageScaleToTotalPixels", title="About 1 megapixel", image=img, upscale_method="lanczos", megapixels=1.0, resolution_steps=8)[0]
    with b.stage("Redraw"):
        img = redraw(b, f, img, 0.6)
    save(b, img)
