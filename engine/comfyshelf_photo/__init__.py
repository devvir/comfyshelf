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
            "drawn": ("FLOAT", {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.05,
                                "tooltip": "How much of what the model drew is taken in place of the photograph's own shapes. 0: every face is the photograph's. 1: the model's, softened."}),
            "softness": ("FLOAT", {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.05,
                                   "tooltip": "How soft what the model drew is made before it is taken, so it is no sharper than the rest of the photograph."}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "keep"
    CATEGORY = "image/postprocessing"
    DESCRIPTION = ("The photograph with the colours and tones of a restored picture of it. As much of what the model drew as "
                   "asked for is taken, softened to the photograph's own sharpness and under its grain.")

    def keep(self, photo, restored, strength, detail, drawn=0.0, softness=0.5):
        import torch

        from .keep import keep
        if strength <= 0 or photo.shape[0] == 0 or restored.shape[0] == 0:
            return (photo,)
        out = [keep(photo[i].float().cpu().numpy(), restored[min(i, restored.shape[0] - 1)].float().cpu().numpy(), strength, detail, drawn, softness)
               for i in range(photo.shape[0])]
        import numpy as np
        return (torch.from_numpy(np.stack(out).astype(np.float32)).to(photo.device),)


NODE_CLASS_MAPPINGS = {"ShelfKeepPhoto": ShelfKeepPhoto}
NODE_DISPLAY_NAME_MAPPINGS = {"ShelfKeepPhoto": "Keep the photograph (restored colours and tones)"}
