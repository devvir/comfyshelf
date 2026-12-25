"""engine/comfyshelf_photo/keep.py: a photograph keeps its own detail and takes a restored picture's colours and tones."""
import importlib.util
from pathlib import Path

import numpy as np


def _module():
    spec = importlib.util.spec_from_file_location("keep", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_photo" / "keep.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _fine(a: np.ndarray, radius: float = 3) -> np.ndarray:
    """What a picture's brightness holds finer than a few pixels."""
    y = a @ np.array([0.299, 0.587, 0.114])
    return y - _module()._blur(y, radius)


def _scene():
    """A scene of coloured areas; the photograph of it (faded, with a green cast and its own fine detail); and a
    restored picture (the scene's colours and contrast, smaller, with fine detail of the model's own)."""
    rng = np.random.default_rng(4)
    h, w = 240, 180
    scene = np.zeros((h, w, 3))
    scene[:80] = (0.35, 0.6, 0.9)                       # sky
    scene[80:160] = (0.85, 0.6, 0.45)                   # skin
    scene[160:] = (0.15, 0.55, 0.45)                    # water
    own = rng.normal(0, 0.05, (h, w, 1))                # what the photograph holds in fine detail
    photo = np.clip((scene.mean(axis=2, keepdims=True) * 0.5 + scene * 0.15 + 0.25) * (0.9, 1.0, 0.85) + own * 0.5, 0, 1)
    drawn = rng.normal(0, 0.08, (h // 2, w // 2, 1))    # what the model drew: other detail altogether
    small = _module()._sized(scene, w // 2, h // 2)
    return scene, photo, np.clip(small + drawn, 0, 1), own


def test_the_detail_is_the_photographs_and_the_colours_the_restored_pictures():
    k = _module()
    scene, photo, restored, own = _scene()
    out = k.keep(photo, restored)
    assert out.shape == photo.shape and 0 <= out.min() and out.max() <= 1      # the photograph's size, not the model's
    for rows, colour in ((slice(20, 60), scene[0, 0]), (slice(100, 140), scene[100, 0]), (slice(180, 220), scene[200, 0])):
        got = out[rows, 40:140].mean(axis=(0, 1))
        assert np.abs(got - colour).max() < 0.06, (got, colour)                # each area in the restored colour
        assert np.abs(photo[rows, 40:140].mean(axis=(0, 1)) - colour).max() > 0.15
    mine, theirs = _fine(out)[10:-10, 10:-10].ravel(), _fine(photo)[10:-10, 10:-10].ravel()
    assert np.corrcoef(mine, theirs)[0, 1] > 0.9                               # its fine detail: the photograph's own
    big = k._sized(restored, 180, 240)
    assert abs(np.corrcoef(mine, _fine(big)[10:-10, 10:-10].ravel())[0, 1]) < 0.2   # and nothing of what the model drew


def test_strength_and_detail():
    k = _module()
    _, photo, restored, _ = _scene()
    assert np.array_equal(k.keep(photo, restored, strength=0), photo)          # 0: the photograph as it is
    half, whole = k.keep(photo, restored, strength=0.5), k.keep(photo, restored)
    assert np.allclose(half, (photo + whole) / 2, atol=1e-6)
    faint, lifted = _fine(k.keep(photo, restored, detail=0)).std(), _fine(whole).std()
    assert abs(faint - _fine(photo).std()) < 0.003 and faint < lifted <= faint * k.MOST + 1e-6
    flat = np.full((40, 30, 3), 0.5)
    assert np.isfinite(k.keep(flat, flat)).all()                               # a flat picture: nothing to divide by


def test_what_the_model_drew_is_taken_by_degrees_softened_and_under_the_photographs_grain():
    """A middle ground between the photograph's own faces and the model's: as much of the model's shapes as asked,
    never sharper than asked, with the photograph's grain over them."""
    k = _module()
    _, photo, restored, _ = _scene()
    big = k._sized(restored, 180, 240)
    shapes = lambda a, r=1.2: (k._blur(a @ k._TO[0], r) - k._blur(a @ k._TO[0], 3.5))[100:140, 30:150].ravel()  # finer than areas, coarser than grain, inside one area
    like = lambda a, b: float(np.corrcoef(shapes(a), shapes(b))[0, 1])
    none, half, whole = (k.keep(photo, restored, drawn=d, softness=0.3) for d in (0, 0.5, 1))
    assert like(none, big) < 0.2 < like(half, big) < like(whole, big) and like(whole, big) > 0.8   # more of the model's shapes by degrees
    assert like(none, photo) > like(half, photo) > like(whole, photo)
    grain = lambda a: _fine(a, 1.0)[100:140, 30:150].ravel()
    assert np.corrcoef(grain(whole), grain(photo))[0, 1] > 0.7                                      # the grain: the photograph's, all the way
    sharp, soft = k.keep(photo, restored, drawn=1, softness=0), k.keep(photo, restored, drawn=1, softness=1)
    assert shapes(soft).std() < shapes(sharp).std()                                       # softer when asked
    assert np.array_equal(k.keep(photo, restored), none)                                            # nothing of it unless asked
