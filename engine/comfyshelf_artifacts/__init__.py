"""ComfyShelf's artifacts in the engine (app/artifacts.py in ComfyShelf): built into the engine's image.

ShelfArtifact ("Keep as artifact") saves the pictures given to it, like Save Image, and says what they show (its
label). ComfyShelf names its files so they wait apart from the gallery's, then keeps them as artifacts of the image
the same job saves: a step on the way to it, to look at and compare later. Outside ComfyShelf it saves like Save Image.
"""
from __future__ import annotations

import nodes


class ShelfArtifact(nodes.SaveImage):
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "images": ("IMAGE", {"tooltip": "The pictures to keep."}),
            "label": ("STRING", {"default": "Step", "tooltip": "What the pictures show, as the artifact's name."}),
            "filename_prefix": ("STRING", {"default": "artifacts/ComfyUI"}),
        }, "hidden": {"prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"}}

    CATEGORY = "image"
    DESCRIPTION = "Keeps the pictures of a step as artifacts of the job's final image, outside the gallery."

    def save_images(self, images, label="Step", filename_prefix="artifacts/ComfyUI", prompt=None, extra_pnginfo=None):
        return super().save_images(images=images, filename_prefix=filename_prefix, prompt=prompt, extra_pnginfo=extra_pnginfo)


NODE_CLASS_MAPPINGS = {"ShelfArtifact": ShelfArtifact}
NODE_DISPLAY_NAME_MAPPINGS = {"ShelfArtifact": "Keep as artifact"}
