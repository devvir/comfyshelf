"""TEMPORARY: remove this pack, its line in the Dockerfile, its fixture entry and templates/Video/repair_trim_colours
once the videos it is for are repaired.

Videos trimmed by ComfyShelf before 2026-12-20 carry no colour tags, so they are read with BT.601's conversion
instead of the BT.709 they were made with: a magenta-red cast. A video extended from one took the cast into all its
frames (its new part was made from the miscoloured last frame). Repair trim colours undoes that conversion: the
colours as read (BT.601) taken back to the video's YUV, then read as BT.709.
"""
from __future__ import annotations


def _to_yuv(kr: float, kb: float) -> list[list[float]]:
    """RGB to Y, Cb, Cr (all 0-1 scaled alike) with a standard's luma weights."""
    kg = 1 - kr - kb
    return [[kr, kg, kb], [-kr / (2 * (1 - kb)), -kg / (2 * (1 - kb)), 0.5], [0.5, -kg / (2 * (1 - kr)), -kb / (2 * (1 - kr))]]


def _inverse(m: list[list[float]]) -> list[list[float]]:
    (a, b, c), (d, e, f), (g, h, i) = m
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return [[(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
            [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]]


def _times(x: list[list[float]], y: list[list[float]]) -> list[list[float]]:
    return [[sum(x[r][k] * y[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


FIX = _times(_inverse(_to_yuv(0.2126, 0.0722)), _to_yuv(0.299, 0.114))  # read as BT.601 -> the file's YUV -> read as BT.709


class ShelfRepairTrimColours:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "images": ("IMAGE", {"tooltip": "The frames of a video trimmed by ComfyShelf before 2026-12-20, or extended from one."}),
            "strength": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.05, "tooltip": "1 undoes the cast fully."}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "repair"
    CATEGORY = "image/color"
    DESCRIPTION = "Temporary: undoes the colour cast of videos trimmed by ComfyShelf before 2026-12-20."

    def repair(self, images, strength=1.0):
        import torch
        m = torch.tensor(FIX, dtype=images.dtype, device=images.device)
        out = images.clone()
        for k in range(0, images.shape[0], 16):  # a few frames at a time: a long video's frames twice over would not fit
            rgb = images[k:k + 16, ..., :3]
            fixed = torch.einsum("...c,dc->...d", rgb, m).clamp(0, 1)
            out[k:k + 16, ..., :3] = rgb + (fixed - rgb) * strength
        return (out,)


NODE_CLASS_MAPPINGS = {"ShelfRepairTrimColours": ShelfRepairTrimColours}
NODE_DISPLAY_NAME_MAPPINGS = {"ShelfRepairTrimColours": "Repair trim colours (temporary)"}
