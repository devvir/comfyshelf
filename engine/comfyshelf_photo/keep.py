"""A photograph kept as it is, with the colours and tones of a restored picture of it.

A model that restores an old photograph draws the whole picture again. Where the photograph is soft or blurred
there is nothing to restore, so the model draws new faces. What it does get right is the colour of each thing (the
sky, the skin, the water) and the light and dark of each area. So the two are split by size:

- the fine detail (edges, faces, grain) is the photograph's own, untouched by the model;
- the colour of each place, and how light or dark each area is, come from the restored picture, smoothed so that
  nothing the model drew in detail comes with them.

Brightness and colour are separated (Y, Cb, Cr). The brightness is the restored picture's, blurred wide, plus what
the photograph has finer than that blur. The colour is the restored picture's, blurred a little. No torch and no
ComfyUI here: numbers alone, so it is tested without an engine (tests/test_photo_keep.py)."""
from __future__ import annotations

import numpy as np

TONE = 0.02     # the blur that splits areas from detail, as a share of the picture's longer side
COLOUR = 0.006  # the blur of the colours taken, likewise: wide enough to forgive a restored picture a few pixels off
MOST = 1.8      # the photograph's detail is never made more than this much stronger

_TO = np.array([[0.299, 0.587, 0.114], [-0.168736, -0.331264, 0.5], [0.5, -0.418688, -0.081312]])
_BACK = np.linalg.inv(_TO)


def _box(a: np.ndarray, r: int, axis: int) -> np.ndarray:
    """The mean of each run of 2r + 1 values along an axis, the edges held."""
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
    n = a.shape[axis]
    hi, lo = [slice(None)] * a.ndim, [slice(None)] * a.ndim
    hi[axis], lo[axis] = slice(2 * r + 1, 2 * r + 1 + n), slice(0, n)
    return (c[tuple(hi)] - c[tuple(lo)]) / (2 * r + 1)


def _blur(a: np.ndarray, radius: float) -> np.ndarray:
    """A Gaussian blur of that radius, near enough: three box blurs each way (sums alone, whatever the radius)."""
    r = max(1, int(round(radius * 0.87)))  # three boxes of half-width r are a Gaussian of deviation about r × 1.15
    out = np.asarray(a, dtype=np.float64)
    for _ in range(3):
        out = _box(_box(out, r, 0), r, 1)
    return out


def _sized(a: np.ndarray, width: int, height: int) -> np.ndarray:
    """A picture at another size (a restored picture at its photograph's): each value from the four around its place."""
    h, w = a.shape[:2]
    if (h, w) == (height, width):
        return a
    ys, xs = (np.arange(height) + 0.5) * h / height - 0.5, (np.arange(width) + 0.5) * w / width - 0.5
    y0, x0 = np.clip(np.floor(ys).astype(int), 0, h - 1), np.clip(np.floor(xs).astype(int), 0, w - 1)
    y1, x1 = np.clip(y0 + 1, 0, h - 1), np.clip(x0 + 1, 0, w - 1)
    fy, fx = np.clip(ys - y0, 0, 1)[:, None, None], np.clip(xs - x0, 0, 1)[None, :, None]
    top, bottom = a[y0][:, x0] * (1 - fx) + a[y0][:, x1] * fx, a[y1][:, x0] * (1 - fx) + a[y1][:, x1] * fx
    return top * (1 - fy) + bottom * fy


def framed(photo: np.ndarray, shape: float) -> np.ndarray:
    """The photograph cut to a picture's shape (width over height), from its middle: a model is given the photograph
    at a shape it knows, its sides or its top and bottom cut evenly, and the restored picture shows that part."""
    h, w = photo.shape[:2]
    if abs(w / h - shape) < 0.002:
        return photo
    if w / h > shape:
        keep_w = max(1, round(h * shape))
        left = (w - keep_w) // 2
        return photo[:, left:left + keep_w]
    keep_h = max(1, round(w / shape))
    top = (h - keep_h) // 2
    return photo[top:top + keep_h]


SOFT = (0.0015, 0.008)  # the blur the model's detail is given, as a share of the longer side: from softness 0 to 1


def keep(photo: np.ndarray, restored: np.ndarray, strength: float = 1.0, detail: float = 1.0, drawn: float = 0.0, softness: float = 0.5) -> np.ndarray:
    """The photograph (height × width × 3, 0 to 1) with the restored picture's colours and tones, at the photograph's
    own resolution (cut to the part the restored picture shows, when the model was given it at another shape).
    strength: how much of them (0: the photograph as it is). detail: how much the photograph's fine detail is
    lifted to suit the restored contrast (0: as faint as in the photograph; 1: as strong as the restored picture's
    contrast calls for, at most MOST times).
    drawn: how much of what the model drew is taken, in place of the photograph's own shapes (0: none, the faces are
    the photograph's; 1: the model's). What is taken is first made as soft as softness says (0: nearly as sharp as
    the model drew it; 1: quite blurred), and the photograph's grain always lies over it, so a redrawn face is no
    cleaner than the rest of the picture."""
    p = np.clip(np.asarray(photo, dtype=np.float64)[..., :3], 0, 1)
    if strength <= 0:
        return p
    r = np.asarray(restored, dtype=np.float64)[..., :3]
    p = framed(p, r.shape[1] / r.shape[0])
    h, w = p.shape[:2]
    r = np.clip(_sized(r, w, h), 0, 1)
    side = max(h, w)
    yp, yr = p @ _TO[0], r @ _TO[0]
    wide = max(2.0, side * TONE)
    areas_p, areas_r = _blur(yp, wide), _blur(yr, wide)
    # a faded photograph's detail is faint with it: lifted by as much as the restored picture's contrast is greater
    gain = 1.0 + detail * (float(np.clip(areas_r.std() / max(areas_p.std(), 1e-6), 1.0, MOST)) - 1.0)
    drawn = float(np.clip(drawn, 0, 1))
    if drawn > 0:
        # shapes (finer than areas, coarser than grain) part the photograph's, part the model's, softened; grain the photograph's
        fine = max(1.0, side * (SOFT[0] + float(np.clip(softness, 0, 1)) * (SOFT[1] - SOFT[0])))
        soft_p, soft_r = _blur(yp, fine), _blur(yr, fine)
        y = areas_r + (yp - soft_p) * gain + (1 - drawn) * (soft_p - areas_p) * gain + drawn * (soft_r - areas_r)
    else:
        y = areas_r + (yp - areas_p) * gain
    few = max(1.0, side * COLOUR)
    out = np.stack([y, _blur(r @ _TO[1], few), _blur(r @ _TO[2], few)], axis=-1) @ _BACK.T
    return np.clip(p + strength * (np.clip(out, 0, 1) - p), 0, 1)
