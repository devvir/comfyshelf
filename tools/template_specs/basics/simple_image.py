from .._parts import generate, save, sdxl

SPEC = {
    "title": "Simple image (SDXL)",
    "purpose": "The smallest workflow that makes a picture.",
    "description": "A model, a prompt and one pass of the sampler, nothing else. It is the plainest way to see how a workflow "
                   "is built, and a starting point for your own. Any SDXL checkpoint works.",
    "tags": ["Image", "Text to Image", "SDXL"],
    "vram": 8,
}


def build(b):
    f = sdxl(b, "a lighthouse on a cliff at sunset, dramatic sky, highly detailed")
    with b.stage("Generate"):
        img = generate(b, f, 1024, 1024)
    save(b, img)
