"""Each effect rendered, and measured against the same clip without it: it changes what it says, as it says."""
import numpy as np
import pytest
from media import frames, make, needs_tools, sound
from test_adapters import project, render

from reel.adapters.ffmpeg import FFprobe

pytestmark = needs_tools


@pytest.fixture(scope="module")
def m(tmp_path_factory):
    return make(tmp_path_factory.mktemp("media"))


@pytest.fixture(scope="module")
def probe():
    return FFprobe()


def rendered(tmp_path, m, probe, media, kind=None, params=None):
    edits = [{"edit": "insert", "track": "v1", "media": media, "id": "C", "length": 24}]
    if kind:
        edits.append({"edit": "add_effect", "clip": "C", "kind": kind, "params": params or {}})
    folder = tmp_path / f"{kind or 'plain'}-{len(list(tmp_path.iterdir()))}"
    folder.mkdir()
    return render(folder, m, project(m, probe, edits))


def detail(f):  # how much neighbouring pixels differ: edges and grain
    return np.abs(np.diff(f, axis=1)).mean() + np.abs(np.diff(f, axis=0)).mean()


def test_sharpen_and_blur_raise_and_lower_the_detail(tmp_path, m, probe):
    plain = frames(rendered(tmp_path, m, probe, "edges"))[12]
    sharp = frames(rendered(tmp_path, m, probe, "edges", "sharpen", {"amount": 2.0}))[12]
    soft = frames(rendered(tmp_path, m, probe, "edges", "blur", {"radius": 3.0}))[12]
    assert detail(sharp) > detail(plain) * 1.1 and detail(soft) < detail(plain) * 0.7


def test_denoise_smooths_grain(tmp_path, m, probe):
    plain = frames(rendered(tmp_path, m, probe, "noisy"))
    clean = frames(rendered(tmp_path, m, probe, "noisy", "denoise", {"strength": 10.0}))
    assert detail(clean[12]) < detail(plain[12]) * 0.6
    assert np.abs(np.diff(clean, axis=0)).mean() < np.abs(np.diff(plain, axis=0)).mean() * 0.6  # from frame to frame too


def test_vignette_darkens_the_corners_and_not_the_middle(tmp_path, m, probe):
    plain = frames(rendered(tmp_path, m, probe, "gray"))[12]
    dark = frames(rendered(tmp_path, m, probe, "gray", "vignette", {"strength": 0.8}))[12]
    corner = lambda f: (f[:6, :6].mean() + f[-6:, -6:].mean()) / 2
    middle = lambda f: f[20:28, 28:36].mean()
    assert corner(dark) < corner(plain) - 40 and abs(middle(dark) - middle(plain)) < 15


def test_mirror_turns_the_picture_round(tmp_path, m, probe):
    plain = frames(rendered(tmp_path, m, probe, "grad"))[0]
    turned = frames(rendered(tmp_path, m, probe, "grad", "mirror"))[0]
    assert plain[:, :8].mean() < 40 < 215 < plain[:, -8:].mean()  # dark at the left
    assert turned[:, :8].mean() > 215 and turned[:, -8:].mean() < 40


def test_bass_and_treble_raise_the_low_and_the_high_sounds(tmp_path, m, probe):
    def bands(path):
        a = sound(path)[4800:43200]
        spectrum = np.abs(np.fft.rfft(a))
        freq = np.fft.rfftfreq(len(a), 1 / 48000)
        return spectrum[(freq > 40) & (freq < 80)].sum(), spectrum[(freq > 7000) & (freq < 9000)].sum()
    low, high = bands(rendered(tmp_path, m, probe, "hum"))
    low2, high2 = bands(rendered(tmp_path, m, probe, "hum", "bass_treble", {"bass": 12.0}))
    low3, high3 = bands(rendered(tmp_path, m, probe, "hum", "bass_treble", {"treble": -15.0}))
    assert low2 > low * 2 and abs(high2 - high) < high * 0.5
    assert high3 < high * 0.4 and abs(low3 - low) < low * 0.5



def test_a_preview_blurs_as_much_as_the_export(tmp_path, m, probe):
    from reel.adapters.mlt.render import MeltRenderer
    edits = [{"edit": "insert", "track": "v1", "media": "edges_big", "id": "C", "length": 24},
             {"edit": "add_effect", "clip": "C", "kind": "blur", "params": {"radius": 12.0}}]
    p = project(m, probe, edits, size=(256, 192))
    export = frames(render(tmp_path, m, p), 32, 24)[12]  # the export, seen at the preview's size
    out = tmp_path / "small.png"
    MeltRenderer(str(tmp_path / "w")).frame(p, lambda k: m[k], 12, 32, str(out))
    preview = frames(str(out), 32, 24)[0]
    inside = (slice(2, -2), slice(2, -2))  # melt's own scaling darkens the outermost column of a tiny preview
    # an eighth of the size: a blur of 12 pixels of the export is 1.5 of the preview's (12 of them would leave a smear)
    assert abs(detail(preview[inside]) - detail(export[inside])) < detail(export[inside]) * 0.25
