"""The same picture: a re-run, an enhanced version, a copy, the same image saved twice. Two things are kept of each
image. 256 bits that say, for a 16 by 16 grid of its brightness, whether each cell is brighter than the one to its
right: two pictures that are the same but for size, compression or a small retouch differ in few of them. And its
colours on an 8 by 8 grid: pictures with large even areas have few edges to tell them apart, so two of those are the
same only if their colours are in the same places too. The closeness is the lower of the two."""
from __future__ import annotations

import numpy as np
from PIL import Image

from . import Measure
from .composition import MEASURE as COLOURS

GRID = 16
BITS = GRID * GRID // 8  # the bytes the edges take; the colours follow


class Same(Measure):
    def of(self, small: Image.Image) -> np.ndarray:
        g = np.asarray(small.convert("L").resize((GRID + 1, GRID), Image.Resampling.BOX), dtype=np.int16)
        return np.concatenate([np.packbits(g[:, 1:] > g[:, :-1]), COLOURS.of(small)])

    def close(self, one: np.ndarray, all_: np.ndarray) -> np.ndarray:
        differ = np.unpackbits(np.bitwise_xor(all_[:, :BITS], one[:BITS]), axis=1).sum(axis=1)  # bits that differ, of 256
        # unrelated pictures differ in about half their bits: that is "nothing alike", none is "the same"
        edges = 100.0 * (1.0 - differ / (GRID * GRID / 2))
        return np.minimum(edges, COLOURS.close(one[BITS:], all_[:, BITS:]))


MEASURE = Same("same", "Same picture", "re-runs, enhanced versions, copies", 30, default=80, size=BITS + 192)
