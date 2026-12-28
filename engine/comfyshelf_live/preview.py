"""A video's preview while it is made shows frames from across its whole length, side by side.

ComfyUI's quick preview (the latent turned to colours by a fixed formula, no decoding) shows one frame: the first.
For a video made from a picture that is the picture itself, which says nothing of what is being made, and for a long
video made all at once (MiniMax H3's, over an hour) nothing is seen of the other two minutes until the end. Here the
same formula is applied to a few frames spread over the video and laid out as one picture: a few steps in, it shows
whether the whole video goes where it should, and a job that does not can be cancelled.

A picture the formula leaves black, white or flat (values far from what it expects) is stretched to what it holds,
and values that are not numbers count as nothing, so the preview always shows what there is to see.

A small decoder for previews (TAESD, when its file is in vae_approx) decodes a video's first frame only, and where
it answers nothing but black the whole preview is black (seen with MiniMax H3 on Intel cards, for every model of
the family and every length). So the preview of a video model's latent is always the formula's frames here, also when
it holds one frame (MiniMax H3's image models make a picture as a video of one frame: it went to the small decoder,
and was black). The small decoder keeps the latents of picture models.

The first preview of each job says in the engine's log what it was made from: the latent's shape and the range of
its values, nothing of the job itself.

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


def exposed(lo: float, mid: float, hi: float) -> bool:
    """Whether a picture whose values run from lo to hi (its 1st and 99th hundredths) around mid (its middle one),
    black at 0 and white at 1, shows something as it is: not nearly all dark or all light, and not flat."""
    return 0.08 <= mid <= 0.92 and hi - lo >= 0.1


def about(latents: np.ndarray, shape: tuple) -> str:
    """What a preview was made from, for the engine's log: numbers only."""
    lat = np.asarray(latents, dtype=np.float32)
    ok = np.isfinite(lat)
    if not ok.any():
        return f"latent {tuple(shape)}: no value is a number"
    v = lat[ok]
    return (f"latent {tuple(shape)}: values {v.min():.3g} to {v.max():.3g}, mean {v.mean():.3g}, spread {v.std():.3g}"
            + ("" if ok.all() else f", {100 * (1 - ok.mean()):.1f}% not numbers"))


def picture(latents: np.ndarray, factors: np.ndarray, bias: np.ndarray | None = None) -> np.ndarray:
    """latents: [n, channels, height, width], the frames chosen. factors: [3, channels], bias: [3] (the latent
    format's colours). The frames as one picture, rows of tiles: uint8 [rows × height, cols × width, 3]."""
    lat = np.nan_to_num(np.asarray(latents, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    n, _, h, w = lat.shape
    rgb = np.einsum("nchw,kc->nhwk", lat, np.asarray(factors, dtype=np.float32))
    if bias is not None:
        rgb = rgb + np.asarray(bias, dtype=np.float32)
    rgb = np.nan_to_num((rgb + 1.0) / 2.0, nan=0.5, posinf=1.0, neginf=0.0)
    lo, mid, hi = (float(v) for v in np.percentile(rgb, (1, 50, 99)))
    if hi > lo and not exposed(lo, mid, hi):  # black, white or flat as the formula has it: what it holds, stretched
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
    """ComfyUI's previewer, for a video's latent: frames from across the video (picture), whichever previewer
    ComfyUI chose (its formula's, or a small decoder's). A picture's latent, and anything that goes wrong here, is
    ComfyUI's own preview as before."""
    import latent_preview
    from PIL import Image

    base = latent_preview.Latent2RGBPreviewer

    class AcrossTheVideo(base):
        own = None    # ComfyUI's previewer for this latent, when it is not the formula's (a small decoder): for pictures
        said = False  # the first preview of a job is described in the log

        def _own(self, x0):
            return self.own.decode_latent_to_preview(x0) if self.own is not None else super().decode_latent_to_preview(x0)

        def _plain(self, x0):
            """ComfyUI's own formula (the first frame): for a video model's latent this could not lay out."""
            try:
                return super().decode_latent_to_preview(x0)
            except Exception:  # noqa: BLE001 - nor that: whatever previewer ComfyUI chose
                return self._own(x0)

        def decode_latent_to_preview(self, x0):
            try:
                x = self.latent_rgb_factors_reshape(x0) if self.latent_rgb_factors_reshape is not None else x0
                if getattr(x, "ndim", 0) != 5:
                    return self._own(x0)  # a picture model's latent
                chosen = x[0][:, places(int(x.shape[2]))].movedim(1, 0).float().cpu().numpy()  # only these leave the card
                if not self.said:
                    self.said = True
                    print(f"comfyshelf_live: a video's preview, from {about(chosen, tuple(x.shape))}", flush=True)
                bias = self.latent_rgb_factors_bias
                img = Image.fromarray(picture(chosen, self.latent_rgb_factors.float().cpu().numpy(),
                                              None if bias is None else bias.float().cpu().numpy()))
                scale = WIDE / max(img.size)
                return img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.BILINEAR) if scale > 1 else img
            except Exception as e:  # noqa: BLE001 - a latent this does not know: ComfyUI's own
                if not self.said:
                    self.said = True
                    print(f"comfyshelf_live: a video's preview is ComfyUI's own ({type(e).__name__}: {e})", flush=True)
                return self._plain(x0) if getattr(x0, "ndim", 0) == 5 else self._own(x0)

    get = latent_preview.get_previewer

    def get_previewer(device, latent_format, *args, **kwargs):
        p = get(device, latent_format, *args, **kwargs)
        if type(p) is base:
            p.__class__ = AcrossTheVideo
            return p
        factors = getattr(latent_format, "latent_rgb_factors", None)
        if p is None or factors is None or getattr(latent_format, "latent_dimensions", 2) != 3:
            return p  # no previews asked for, a latent with no formula, or a picture's: as ComfyUI has it
        try:  # a video with a small decoder: the formula's frames for the video, the decoder for a still of it
            mine = AcrossTheVideo(factors, getattr(latent_format, "latent_rgb_factors_bias", None), getattr(latent_format, "latent_rgb_factors_reshape", None))
            mine.own = p
            return mine
        except Exception:  # noqa: BLE001
            return p

    latent_preview.get_previewer = get_previewer
