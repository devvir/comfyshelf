"""ComfyShelf's photograph nodes in the engine (templates/Edit): built into the engine's image.

Keep the photograph gives a photograph the colours and tones of a restored picture of it and keeps its own detail,
so nothing a model drew replaces a face (keep.py)."""
from __future__ import annotations


class ShelfKeepPhoto:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "photo": ("IMAGE", {"tooltip": "The photograph. Its detail is kept as it is."}),
            "restored": ("IMAGE", {"tooltip": "A restored picture of the same photograph. Its colours and tones are taken."}),
            "strength": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.05,
                                   "tooltip": "How much of the restored colours and tones the photograph takes. 0 leaves it as it is."}),
            "detail": ("FLOAT", {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.05,
                                 "tooltip": "How much the photograph's fine detail is strengthened to suit the restored contrast. 0 keeps it as faint as it is."}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "keep"
    CATEGORY = "image/postprocessing"
    DESCRIPTION = ("The photograph with the colours and tones of a restored picture of it. The photograph's own detail "
                   "is kept, so faces stay the photograph's.")

    def keep(self, photo, restored, strength, detail):
        import torch

        from .keep import keep
        if strength <= 0 or photo.shape[0] == 0 or restored.shape[0] == 0:
            return (photo,)
        out = [keep(photo[i].float().cpu().numpy(), restored[min(i, restored.shape[0] - 1)].float().cpu().numpy(), strength, detail)
               for i in range(photo.shape[0])]
        import numpy as np
        return (torch.from_numpy(np.stack(out).astype(np.float32)).to(photo.device),)


NODE_CLASS_MAPPINGS = {"ShelfKeepPhoto": ShelfKeepPhoto}
NODE_DISPLAY_NAME_MAPPINGS = {"ShelfKeepPhoto": "Keep the photograph (restored colours and tones)"}
