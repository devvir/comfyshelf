"""A new part of a video given the colours the video ends on.

Wan draws the frames it makes with a look of its own: a little more contrast and colour than the picture it was
given. Inside one clip nobody sees it. Where a new part is joined to a video, the look steps in the middle of the
playback, and the seam shows.

The step is measured where the two show the same thing: frames of the new part against frames of the video that
show the same moment (the frames a continued part draws again), or, for a part made from the last frame alone, its
first new frames against that last frame, a quarter of a second on. From the two sets of frames comes one change,
which takes the part's colours to the video's; it is applied to every frame of the part alike, so what changes
within the part (the light, what comes into view) stays.

The change is linear in RGB: the Monge-Kantorovich map between the two colour distributions (their means and
covariances), the standard way to match one picture's colours to another's. No ComfyUI here, and no torch: numbers
alone, so it is tested without an engine (tests/test_video_colour.py). The node applies the change on the card."""
from __future__ import annotations

import numpy as np

EPS = 1e-6
MOST = 3.0   # a colour is never stretched more than this (a flat frame, a fade to black: no measure of a look)


def stats(frames: np.ndarray, every: int = 2) -> tuple[np.ndarray, np.ndarray]:
    """The colours of some frames (n × height × width × 3, 0 to 1), as one distribution: its mean and covariance.
    every: the pixels read, one in this many each way (the distribution of a frame is the same from a quarter of it)."""
    px = np.asarray(frames, dtype=np.float64)[:, ::every, ::every, :3].reshape(-1, 3)
    mean = px.mean(axis=0)
    centred = px - mean
    return mean, centred.T @ centred / max(1, len(px))


def _sqrt(m: np.ndarray) -> np.ndarray:
    w, v = np.linalg.eigh(m)
    return (v * np.sqrt(np.clip(w, 0, None))) @ v.T


def change(part: tuple[np.ndarray, np.ndarray], video: tuple[np.ndarray, np.ndarray], strength: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """What takes the part's colours to the video's, from the colours of frames of each that show the same thing:
    (a 3 × 3 matrix, an offset), for colour' = matrix · colour + offset. strength: how much of it (0: nothing changes).
    Frames with no colours to measure (flat ones) change nothing."""
    (mean_p, cov_p), (mean_v, cov_v) = part, video
    same = np.eye(3), np.zeros(3)
    if strength <= 0 or min(np.trace(cov_p), np.trace(cov_v)) < EPS:
        return same
    w, v = np.linalg.eigh(cov_p)
    w = np.clip(w, EPS, None)
    half, back = (v * np.sqrt(w)) @ v.T, (v / np.sqrt(w)) @ v.T   # the part's covariance to the half, and to minus a half
    t = back @ _sqrt(half @ cov_v @ half) @ back
    gains = np.linalg.eigvalsh((t + t.T) / 2)
    if not np.all(np.isfinite(t)) or gains.max() > MOST or gains.min() < 1 / MOST:
        return same
    t = np.eye(3) + strength * (t - np.eye(3))
    return t, mean_p + strength * (mean_v - mean_p) - t @ mean_p


def apply(frames: np.ndarray, t: np.ndarray, offset: np.ndarray) -> np.ndarray:
    """The frames with the change applied (as the node does on the card): for the tests."""
    return np.clip(np.asarray(frames, dtype=np.float64)[..., :3] @ t.T + offset, 0, 1)
