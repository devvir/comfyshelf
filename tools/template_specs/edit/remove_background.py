from .._parts import load_image, save

SPEC = {
    "title": "Remove the background",
    "purpose": "Cut the subject out of a picture.",
    "description": "BiRefNet finds the subject, such as a person, a product or an animal, and everything else becomes "
                   "transparent. The picture is saved as a PNG with transparency, ready to place on another background. "
                   "The mask is shown too.",
    "tags": ["Image", "Background removal"],
    "vram": 4,
}


def build(b):
    m = b.add("LoadBackgroundRemovalModel", title="Background removal model", bg_removal_name="birefnet.safetensors")
    with b.stage("Picture"):
        img, _ = load_image(b, "Picture")
    with b.stage("Remove the background"):
        mask = b.add("RemoveBackground", bg_removal_model=m[0], image=img)
        clear = b.add("InvertMask", title="Everything but the subject", mask=mask[0])
        b.add("MaskPreview", title="Subject mask", mask=mask[0])
        out = b.add("JoinImageWithAlpha", image=img, alpha=clear[0])[0]
    save(b, out)
