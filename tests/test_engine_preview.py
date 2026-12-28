"""engine/comfyshelf_live/preview.py: a video's preview shows frames from across its whole length."""
import importlib.util
import sys
import types
from pathlib import Path

import numpy as np


def _module():
    spec = importlib.util.spec_from_file_location("pv", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_live" / "preview.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_frames_shown_are_spread_over_the_whole_video():
    pv = _module()
    assert pv.places(1) == [0] and pv.places(8) == [4]                 # a still, a short clip: one, from its middle
    assert pv.places(21) == [2, 7, 13, 18]                            # five seconds of Wan: four
    long = pv.places(700)                                              # two minutes: nine, from start to end
    assert len(long) == 9 and long[0] < 60 and long[-1] > 640 and long == sorted(set(long))
    assert pv.grid(9, 54, 30) == 2 and pv.grid(9, 30, 54) == 4 and pv.grid(4, 40, 40) == 2 and pv.grid(1, 54, 30) == 1


def test_each_frame_is_its_own_tile_in_the_formulas_colours():
    pv = _module()
    lat = np.zeros((4, 2, 3, 5), dtype=np.float32)
    for k in range(4):
        lat[k, 0] = (-1.0, -0.5, 0.5, 1.0)[k]  # channel 0 is the red of the formula
    out = pv.picture(lat, np.array([[1, 0], [0, 0], [0, 0]], dtype=np.float32), np.zeros(3, dtype=np.float32))
    assert out.shape == (6, 10, 3) and out.dtype == np.uint8
    assert [int(out[r * 3, c * 5, 0]) for r in (0, 1) for c in (0, 1)] == [0, 63, 191, 255]  # the tiles in order, row by row
    assert int(out[..., 1].min()) == int(out[..., 1].max()) == 127  # green and blue: the formula's middle


def test_a_video_the_formula_turns_black_still_shows_what_it_holds():
    """Seen with MiniMax H3's long video: a black preview for the whole hour. Values far below what the formula
    expects, or not numbers, are stretched to what they hold instead of clipped to nothing."""
    pv = _module()
    rng = np.random.default_rng(1)
    lat = rng.normal(-40.0, 3.0, (9, 2, 6, 8)).astype(np.float32)
    lat[0, :, 0, 0] = np.nan
    out = pv.picture(lat, np.array([[1, 0], [0, 1], [1, 1]], dtype=np.float32))
    assert out.shape == (18, 24, 3) and out.std() > 30 and 30 < out.mean() < 225
    plain = pv.picture(rng.normal(0.0, 0.4, (4, 2, 6, 8)).astype(np.float32), np.array([[1, 0], [0, 1], [1, 1]], dtype=np.float32))
    assert 80 < plain.mean() < 175  # an ordinary one is left as the formula has it
    # dark all over but for a few bright spots (the formula's colours off by a constant): still stretched
    dark = rng.normal(-1.4, 0.15, (4, 2, 6, 8)).astype(np.float32)
    dark[:, :, 0, :2] = 2.0
    out = pv.picture(dark, np.array([[1, 0], [0, 1], [1, 1]], dtype=np.float32))
    assert 40 < out.mean() < 215 and out.std() > 25
    # values too large for the arithmetic: counted as white or black, never left to make the whole picture black
    wild = rng.normal(0.0, 0.5, (4, 2, 6, 8)).astype(np.float32)
    wild[0, 0, :2] = 3e38
    wild[0, 1, :2] = 3e38
    assert pv.picture(wild, np.array([[1, 1], [1, -1], [1, 1]], dtype=np.float32)).mean() > 60
    assert pv.exposed(0.2, 0.5, 0.8) and not pv.exposed(0.0, 0.01, 0.5) and not pv.exposed(0.45, 0.5, 0.52)
    said = pv.about(lat, (1, 2, 700, 6, 8))
    assert said.startswith("latent (1, 2, 700, 6, 8): values ") and "% not numbers" in said
    assert pv.about(np.full((1, 2, 2, 2), np.nan), (1, 2, 9, 2, 2)) == "latent (1, 2, 9, 2, 2): no value is a number"


class _T:
    """As much of a tensor as the previewer uses."""
    def __init__(self, a): self.a = np.asarray(a)
    ndim = property(lambda self: self.a.ndim)
    shape = property(lambda self: self.a.shape)
    def __getitem__(self, k): return _T(self.a[k])
    def movedim(self, a, b): return _T(np.moveaxis(self.a, a, b))
    def float(self): return self
    def cpu(self): return self
    def numpy(self): return self.a


def test_comfyuis_quick_previewer_gives_the_frames_of_a_video_and_its_own_for_a_picture(monkeypatch):
    pv = _module()

    class Latent2RGBPreviewer:
        def __init__(self, factors, bias=None, reshape=None):
            self.latent_rgb_factors, self.latent_rgb_factors_bias, self.latent_rgb_factors_reshape = _T(factors), bias, reshape
        def decode_latent_to_preview(self, x0): return "its own"

    class Other:
        pass
    class Decoder:  # a small decoder (TAESD): the first frame only, and black where it answers nothing
        def decode_latent_to_preview(self, x0): return "decoded"
    video_fmt = types.SimpleNamespace(latent_rgb_factors=np.ones((3, 2), dtype=np.float32) * 0.2, latent_rgb_factors_bias=None, latent_dimensions=3)
    made = {"video": Latent2RGBPreviewer(np.ones((3, 2), dtype=np.float32) * 0.2), "tae": Other(), "none": None}
    fake = types.SimpleNamespace(Latent2RGBPreviewer=Latent2RGBPreviewer, get_previewer=lambda device, fmt: Decoder() if fmt is video_fmt else made[fmt])
    monkeypatch.setitem(sys.modules, "latent_preview", fake)
    pv.frames_across_a_video()
    p = fake.get_previewer(None, "video")
    img = p.decode_latent_to_preview(_T(np.random.default_rng(2).normal(0, 1, (1, 2, 60, 30, 54)).astype(np.float32)))
    assert img.size == (369, 512)  # nine tiles of 54 × 30, two to a row (as near a square as they go), enlarged
    assert p.decode_latent_to_preview(_T(np.zeros((1, 2, 30, 54), dtype=np.float32))) == "its own"      # a picture
    one = p.decode_latent_to_preview(_T(np.random.default_rng(4).normal(0, 1, (1, 2, 1, 30, 54)).astype(np.float32)))
    assert one.size == (512, 284)  # a video model's latent of one frame (MiniMax H3's image models): the formula's too, one tile
    assert p.decode_latent_to_preview("not a tensor") == "its own"
    assert type(fake.get_previewer(None, "tae")) is Other  # a picture's small decoder (TAESD) is left alone
    assert fake.get_previewer(None, "none") is None       # no previews asked for
    # a video's small decoder: the formula's frames across the video all the same, and the decoder for a still
    d = fake.get_previewer(None, video_fmt)
    assert d.decode_latent_to_preview(_T(np.random.default_rng(3).normal(0, 1, (1, 2, 60, 30, 54)).astype(np.float32))).size == (369, 512)
    # and never the decoder for a video model's latent, even of one frame: it is the one that answers black
    assert d.decode_latent_to_preview(_T(np.random.default_rng(5).normal(0, 1, (1, 2, 1, 30, 54)).astype(np.float32))).size == (512, 284)
    assert d.decode_latent_to_preview(_T(np.zeros((1, 2, 30, 54), dtype=np.float32))) == "decoded"  # a picture model's
