"""The same picture: a re-run, an enhanced version, a copy, the same image saved twice. Each image is reduced to
256 bits that say, for a 16 by 16 grid of its brightness, whether each cell is brighter than the one to its right.
Two pictures that are the same but for size, compression or a small retouch differ in few of those bits."""
from __future__ import annotations

import numpy as np
from PIL import Image

from . import Measure

GRID = 16


class Same(Measure):
    def of(self, small: Image.Image) -> np.ndarray:
        g = np.asarray(small.convert("L").resize((GRID + 1, GRID), Image.Resampling.BOX), dtype=np.int16)
        return np.packbits(g[:, 1:] > g[:, :-1])

    def close(self, one: np.ndarray, all_: np.ndarray) -> np.ndarray:
        differ = np.unpackbits(np.bitwise_xor(all_, one), axis=1).sum(axis=1)  # bits that differ, of 256
        # unrelated pictures differ in about half their bits: that is "nothing alike", none is "the same"
        return 100.0 * (1.0 - differ / (GRID * GRID / 2))


MEASURE = Same("same", "Same picture", "re-runs, enhanced versions, copies", 30, default=80)
