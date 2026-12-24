"""A video's preview while it is made shows frames from across its whole length, side by side.

ComfyUI's quick preview (the latent turned to colours by a fixed formula, no decoding) shows one frame: the first.
For a video made from a picture that is the picture itself, which says nothing of what is being made, and for a long
video made all at once (MiniMax H3's, over an hour) nothing is seen of the other two minutes until the end. Here the
same formula is applied to a few frames spread over the video and laid out as one picture: a few steps in, it shows
whether the whole video goes where it should, and a job that does not can be cancelled.

A frame the formula turns black or white (values far outside what it expects, or not numbers at all) is stretched
to what it holds, so the preview always shows what there is to see.

The arithmetic is numpy's (picture); only the frames chosen leave the card."""
from __future__ import annotations

import math

import numpy as np

WIDE = 512  # the picture's longer side, in pixels: ComfyUI sends previews no larger


def how_many(frames: int) -> int:
    """How many frames a preview shows of a video with this many latent frames: one of a still or a short clip (as
    before, but from its middle), four of a clip, nine of a long video."""
    return 1 if frames <= 12 else 4 if frames <= 48 else 9


def places(frames: int) -> list[int]:
    """Which latent frames: the middle of each of as many equal stretches of the video."""
    n = how_many(frames)
    return [min(frames - 1, int((k + 0.5) * frames / n)) for k in range(n)]


def grid(n: int, w: int, h: int) -> int:
    """How many tiles to a row, for the picture nearest to a square."""
    return min(range(1, n + 1), key=lambda cols: abs(cols * w - math.ceil(n / cols) * h))


def picture(latents: np.ndarray, factors: np.ndarray, bias: np.ndarray | None = None) -> np.ndarray:
    """latents: [n, channels, height, width], the frames chosen. factors: [3, channels], bias: [3] (the latent
    format's colours). The frames as one picture, rows of tiles: uint8 [rows × height, cols × width, 3]."""
    lat = np.nan_to_num(np.asarray(latents, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    n, _, h, w = lat.shape
    rgb = np.einsum("nchw,kc->nhwk", lat, np.asarray(factors, dtype=np.float32))
    if bias is not None:
        rgb = rgb + np.asarray(bias, dtype=np.float32)
    rgb = (rgb + 1.0) / 2.0
    lo, hi = float(np.percentile(rgb, 1)), float(np.percentile(rgb, 99))
    if (hi < 0.04 or lo > 0.96) and hi > lo:  # all black or all white as the formula has it: what it holds, stretched
        rgb = (rgb - lo) / (hi - lo)
    rgb = (np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)
    cols = grid(n, w, h)
    rows = math.ceil(n / cols)
    out = np.zeros((rows * h, cols * w, 3), dtype=np.uint8)
    for k in range(n):
        r, c = divmod(k, cols)
        out[r * h:(r + 1) * h, c * w:(c + 1) * w] = rgb[k]
    return out


def frames_across_a_video() -> None:
    """ComfyUI's quick previewer, for a video's latent: frames from across the video (picture). Anything else, and
    anything that goes wrong here, is ComfyUI's own preview as before."""
    import latent_preview
    from PIL import Image

    base = latent_preview.Latent2RGBPreviewer

    class AcrossTheVideo(base):
        def decode_latent_to_preview(self, x0):
            try:
                x = self.latent_rgb_factors_reshape(x0) if self.latent_rgb_factors_reshape is not None else x0
                if getattr(x, "ndim", 0) != 5 or x.shape[2] < 2:
                    return super().decode_latent_to_preview(x0)
                chosen = x[0][:, places(int(x.shape[2]))].movedim(1, 0).float().cpu().numpy()  # only these leave the card
                bias = self.latent_rgb_factors_bias
                img = Image.fromarray(picture(chosen, self.latent_rgb_factors.float().cpu().numpy(),
                                              None if bias is None else bias.float().cpu().numpy()))
                scale = WIDE / max(img.size)
                return img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.BILINEAR) if scale > 1 else img
            except Exception:  # noqa: BLE001 - a latent this does not know: ComfyUI's own
                return super().decode_latent_to_preview(x0)

    get = latent_preview.get_previewer

    def get_previewer(device, latent_format, *args, **kwargs):
        p = get(device, latent_format, *args, **kwargs)
        if type(p) is base:
            p.__class__ = AcrossTheVideo
        return p

    latent_preview.get_previewer = get_previewer
