"""Stabilise: measured once, then steadier, at the export's size and a preview's, across a split."""
import numpy as np
import pytest
from media import frames, make, needs_tools
from test_adapters import project, render

from reel.adapters.ffmpeg import FFprobe
from reel.adapters.mlt.render import MeltRenderer
from reel.service import _Never

pytestmark = needs_tools


@pytest.fixture(scope="module")
def m(tmp_path_factory):
    return make(tmp_path_factory.mktemp("media"))


@pytest.fixture(scope="module")
def probe():
    return FFprobe()


def shake(f):
    """How far the picture moves from one frame to the next, in pixels, by phase correlation."""
    moves = []
    for a, b in zip(f, f[1:]):
        A, B = np.fft.fft2(a - a.mean()), np.fft.fft2(b - b.mean())
        r = np.fft.ifft2(A * np.conj(B) / (np.abs(A * np.conj(B)) + 1e-9)).real
        y, x = np.unravel_index(r.argmax(), r.shape)
        h, w = a.shape
        moves.append(abs((x + w // 2) % w - w // 2) + abs((y + h // 2) % h - h // 2))
    return float(np.mean(moves))


def steadied(m, probe, more=()):
    return project(m, probe, [{"edit": "insert", "track": "v1", "media": "shaky", "id": "C", "length": 90},
                              {"edit": "add_effect", "clip": "C", "kind": "stabilise", "params": {"shakiness": 8.0}}, *more],
                   size=(256, 192))


def test_a_shaky_clip_is_measured_once_and_then_drawn_steady(tmp_path, m, probe):
    p = steadied(m, probe)
    plain = shake(frames(render(tmp_path / "a", m, p), 256, 192))  # not measured yet: drawn as it is
    assert plain > 7
    r = MeltRenderer(str(tmp_path / "work"))
    locate = lambda k: m[k]
    preps = r.preparations(p, locate)
    assert [x.label for x in preps] == ["Measure camera shake"]
    seen = []
    preps[0].run(seen.append, _Never())
    assert seen[-1] == 1.0 and r.preparations(p, locate) == []

    out = tmp_path / "steady.mp4"
    from reel.ports import Target
    r.render(p, locate, Target(str(out)), lambda _: None, _Never())
    steady = shake(frames(str(out), 256, 192))
    assert steady < plain * 0.7  # clearly steadier: vid.stab's result varies a little between runs and versions

    # a preview a quarter of the size, from the same measuring
    small = tmp_path / "small.ts"
    r.render(p, locate, Target(str(small), "preview", 0, 90, width=64, container="ts"), lambda _: None, _Never())
    assert shake(frames(str(small), 64, 48)) * 4 < plain * 0.75  # (a preview: smaller, so a little rougher)

    # split in two: the second part is steadied from where it starts, as the whole was
    split = steadied(m, probe, [{"edit": "split", "clip": "C", "at": 40}])
    assert r.preparations(split, locate) == []  # the same source, played the same way: measured already
    out2 = tmp_path / "split.mp4"
    r.render(split, locate, Target(str(out2)), lambda _: None, _Never())
    a, b = frames(str(out), 256, 192), frames(str(out2), 256, 192)
    assert np.abs(a[45:85] - b[45:85]).mean() < 6
