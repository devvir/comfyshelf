"""The same composition: where the light and the colours are in the frame. Images from one seed with other settings,
or one pose redone, are close by this; the same person in another pose is not. Each image is reduced to an 8 by 8
grid of its brightness and its two colour channels."""
from __future__ import annotations

import numpy as np
from PIL import Image

from . import Measure

GRID = 8
FAR = 40.0  # the mean difference per cell (of 255) at which two images have nothing in common


class Composition(Measure):
    def of(self, small: Image.Image) -> np.ndarray:
        g = np.asarray(small.convert("YCbCr").resize((GRID, GRID), Image.Resampling.BOX), dtype=np.uint8)
        return g.reshape(-1)  # 64 cells x (brightness, blue-yellow, red-green)

    def close(self, one: np.ndarray, all_: np.ndarray) -> np.ndarray:
        d = np.abs(all_.astype(np.int16) - one.astype(np.int16)).reshape(len(all_), -1, 3)
        apart = (d[:, :, 0].mean(axis=1) * 2 + d[:, :, 1].mean(axis=1) + d[:, :, 2].mean(axis=1)) / 4  # brightness counts double
        return 100.0 * (1.0 - apart / FAR)


MEASURE = Composition("composition", "Composition", "the same layout, pose and colours", 20, default=70, size=GRID * GRID * 3)
