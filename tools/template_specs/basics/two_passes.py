from .._parts import SDXL, SDXL_NEGATIVE, save

SPEC = {
    "title": "Two passes (SDXL)",
    "purpose": "Lay out a picture with one model and paint it with another.",
    "description": "The first pass sets the poses and the layout. The second pass draws the picture again over it, with its "
                   "own model and its own prompt, so one checkpoint can compose and another can give the look. The second "
                   "pass's denoise sets how much changes. At 0.65 the layout stays and most of the surface is new.",
    "tags": ["Image", "Text to Image", "Image to Image", "SDXL"],
    "vram": 10,
}

SAMPLING = {"steps": 30, "cfg": 6.0, "sampler_name": "dpmpp_2m", "scheduler": "karras"}


def build(b):
    first = b.add("CheckpointLoaderSimple", title="First pass model", ckpt_name=SDXL)
    second = b.add("CheckpointLoaderSimple", title="Second pass model", ckpt_name=SDXL)
    with b.stage("Prompt"):
        p1 = b.text(first[1], "two friends laughing at a street market, candid photo", "First pass prompt")
        n1 = b.text(first[1], SDXL_NEGATIVE, "First pass negative prompt")
        p2 = b.text(second[1], "two friends laughing at a street market, candid photo, golden hour, film grain", "Second pass prompt")
        n2 = b.text(second[1], SDXL_NEGATIVE, "Second pass negative prompt")
    with b.stage("First pass"):
        size = b.add("EmptyLatentImage", title="Size", width=1024, height=1024, batch_size=1)
        lay = b.add("KSampler", title="First pass", model=first[0], positive=p1, negative=n1, latent_image=size[0], seed=0, denoise=1.0, **SAMPLING)
        look = b.add("VAEDecode", samples=lay[0], vae=first[2])
        b.add("PreviewImage", title="First pass (not saved)", images=look[0])
    with b.stage("Second pass"):
        s = b.add("KSampler", title="Second pass", model=second[0], positive=p2, negative=n2, latent_image=lay[0], seed=0, denoise=0.65, **SAMPLING)
        img = b.add("VAEDecode", samples=s[0], vae=second[2])[0]
    save(b, img)
