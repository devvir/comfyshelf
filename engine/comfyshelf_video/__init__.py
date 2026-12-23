"""ComfyShelf's long video nodes in the engine (templates/Video): built into the engine's image.

Continue with Wan makes one part of a Wan 2.2 image-to-video that continues the part before, the way Stable Video
Infinity 2.0 Pro is trained to: every part keeps the same anchor picture (who and what the video shows) and takes the
last latent frames of the part before (how things were moving). With the SVI 2.0 Pro LoRAs on both Wan models, parts
chain for minutes without the picture drifting away.

Join video parts puts a part after the frames so far, the frames they share crossfaded, so the seam does not show.

Frame rate as made gives back the rate a video was made at. A video joined from parts reads a rate slightly off
(16 fps reads 15.9988 after one extension, as each join shifts the average). A part made at that rate no longer
matches the video, so ComfyUI encodes the whole video again to join them, and that fails ("Invalid argument:
'<none>'"). The rate snapped back to 16 makes the part match, and the video's frames are copied as they are.
"""
from __future__ import annotations

MAX = 16384


def _with(cond: list, values: dict) -> list:
    """The conditioning with these values set on each of its entries (as ComfyUI's node_helpers does)."""
    return [[t, {**d, **values}] for t, d in cond]


class ShelfWanContinue:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "positive": ("CONDITIONING",),
            "negative": ("CONDITIONING",),
            "anchor": ("LATENT", {"tooltip": "The picture every part keeps to: who and what the video shows."}),
            "length": ("INT", {"default": 81, "min": 1, "max": MAX, "step": 4, "tooltip": "Frames in this part."}),
            "motion_latents": ("INT", {"default": 1, "min": 0, "max": 128, "tooltip": "Latent frames taken from the part before. One is four frames."}),
        }, "optional": {
            "previous": ("LATENT", {"tooltip": "The part before. Without it, this is the first part."}),
        }}

    RETURN_TYPES = ("CONDITIONING", "CONDITIONING", "LATENT")
    RETURN_NAMES = ("positive", "negative", "latent")
    FUNCTION = "make"
    CATEGORY = "conditioning/video_models"
    DESCRIPTION = "One part of a long Wan 2.2 video that continues the part before (Stable Video Infinity 2.0 Pro)."

    def make(self, positive, negative, anchor, length, motion_latents, previous=None):
        import torch
        from comfy import latent_formats, model_management
        a = anchor["samples"].clone()
        b, c, _, h, w = a.shape
        total = (length - 1) // 4 + 1
        empty = torch.zeros([b, 16, total, h, w], device=model_management.intermediate_device())
        if previous is None or motion_latents == 0:
            cond = a
        else:
            cond = torch.cat([a, previous["samples"][:, :, -motion_latents:].clone().to(a)], dim=2)
        pad = latent_formats.Wan21().process_out(torch.zeros(1, c, max(0, total - cond.shape[2]), h, w, dtype=a.dtype, device=a.device))
        cond = torch.cat([cond, pad], dim=2)[:, :, :total]
        mask = torch.ones((1, 1, total, h, w), device=a.device, dtype=a.dtype)
        mask[:, :, :1] = 0.0
        values = {"concat_latent_image": cond, "concat_mask": mask}
        return _with(positive, values), _with(negative, values), {"samples": empty}


class ShelfJoinVideo:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "frames": ("IMAGE", {"tooltip": "The video so far."}),
            "part": ("IMAGE", {"tooltip": "The next part. Its first frames show the same moment as the last frames so far."}),
            "overlap": ("INT", {"default": 5, "min": 0, "max": 4096, "tooltip": "Frames the two share, crossfaded."}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "join"
    CATEGORY = "image/video"
    DESCRIPTION = "The next part after the video so far, the frames they share crossfaded."

    def join(self, frames, part, overlap):
        import torch
        if frames.shape[1:3] != part.shape[1:3]:
            raise ValueError(f"The part is {part.shape[2]}×{part.shape[1]} and the video {frames.shape[2]}×{frames.shape[1]}. Both must be the same size.")
        n = min(overlap, frames.shape[0], part.shape[0])
        if n == 0:
            return (torch.cat([frames, part.to(frames)], dim=0),)
        alpha = torch.linspace(0, 1, n + 2, device=frames.device, dtype=frames.dtype)[1:-1].view(-1, 1, 1, 1)
        blended = (1 - alpha) * frames[-n:] + alpha * part[:n].to(frames)
        return (torch.cat([frames[:-n], blended, part[n:].to(frames)], dim=0),)


# the rates videos are made at: whole numbers, and the NTSC ones (23.976, 29.97...). A rate read from a joined video
# is within a few parts in a hundred thousand of one of them; 24 and 23.976 are a part in a thousand apart.
RATES = [*range(1, 241), *(k * 1000 / 1001 for k in (24, 30, 48, 60, 120))]
NEAR = 4e-4


def as_made(fps: float) -> float:
    """The rate a video was made at, from the rate it reads: the nearest usual rate when it is that close, else as read."""
    best = min(RATES, key=lambda r: abs(r - fps))
    return float(best) if abs(best - fps) <= NEAR * best else float(fps)


class ShelfVideoRate:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"fps": ("FLOAT", {"default": 16.0, "min": 0.01, "max": 1000.0, "step": 0.001, "forceInput": True,
                                               "tooltip": "The video's frame rate, as read from the file."})}}

    RETURN_TYPES = ("FLOAT",)
    RETURN_NAMES = ("fps",)
    FUNCTION = "snap"
    CATEGORY = "image/video"
    DESCRIPTION = "The rate the video was made at (16, 24, 29.97...), for a part that must match it."

    def snap(self, fps):
        return (as_made(fps),)


NODE_CLASS_MAPPINGS = {"ShelfWanContinue": ShelfWanContinue, "ShelfJoinVideo": ShelfJoinVideo, "ShelfVideoRate": ShelfVideoRate}
NODE_DISPLAY_NAME_MAPPINGS = {"ShelfWanContinue": "Continue with Wan (long video)", "ShelfJoinVideo": "Join video parts",
                              "ShelfVideoRate": "Frame rate as made"}
