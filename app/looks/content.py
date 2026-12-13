"""The same content: what is in the picture and how it looks (the subject, the style, the mood), whatever the pose or
the framing. It compares what the automatic scores keep of each image (scores.py: its CLIP embedding), so it covers
the images scored so far, and none where automatic scores are off."""
from __future__ import annotations

import sqlite3

import numpy as np

from . import KEPT, Measure

UNALIKE = 0.5  # the likeness of two unrelated generated images (CLIP calls any two pictures somewhat alike)


class Content(Measure):
    def close(self, one: np.ndarray, all_: np.ndarray) -> np.ndarray:
        a = all_.astype(np.float32)
        a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6)
        o = one.astype(np.float32)
        alike = a @ (o / max(float(np.linalg.norm(o)), 1e-6))
        return 100.0 * (alike - UNALIKE) / (1.0 - UNALIKE)

    def rows(self, c: sqlite3.Connection, profile: int) -> list[tuple[int, bytes]]:
        return c.execute(f"""SELECT i.id, s.emb FROM images i JOIN scores s ON s.sha256 = i.sha256
                             WHERE i.profile = ? AND i.missing IN {KEPT} AND s.emb IS NOT NULL""", (profile,)).fetchall()

    def stamp(self, c: sqlite3.Connection, profile: int) -> tuple:
        return (*c.execute("SELECT count(*), max(at) FROM scores WHERE emb IS NOT NULL").fetchone(),
                *c.execute(f"SELECT count(*), max(id) FROM images WHERE profile = ? AND missing IN {KEPT}", (profile,)).fetchone())


MEASURE = Content("content", "Content", "the same subject, style and mood", 10, default=75, dtype="float16", stored=False)
