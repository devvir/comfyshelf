"""Text: where it is drawn, how it looks at a preview's size, its fades, and how its settings split and join."""
import numpy as np
import pytest
from media import frames, make, needs_tools
from test_adapters import project, render

from reel.adapters.ffmpeg import FFprobe
from reel.adapters.mlt.render import MeltRenderer
from reel.domain import effects
from reel.domain.errors import EditError

T = effects.kind("text")


def test_text_and_colour_settings_are_checked():
    assert T.settle({"text": "Line one\nline: two, 100%", "color": "#FFAA00"})["color"] == "#ffaa00"
    assert T.settle({"text": ""})["text"] == ""  # nothing written
    for bad in ({"color": "orange"}, {"color": "#fff"}, {"text": 5}, {"text": "x" * 2001}):
        with pytest.raises(EditError):
            T.settle(bad)


def test_split_text_keeps_its_fades_at_the_outer_ends_and_joins_back():
    p = T.settle({"fade_in": 1.0, "fade_out": 2.0})
    left, right = T.halves(p, 0.5)
    assert (left["fade_in"], left["fade_out"], right["fade_in"], right["fade_out"]) == (1.0, 0.0, 0.0, 2.0)
    assert T.joined(left, right, 0.5) == p
    assert T.joined({**left, "fade_out": 1.0}, right, 0.5) is None  # a fade where the parts meet would be lost
    assert T.joined(left, {**right, "text": "Other"}, 0.5) is None


def test_a_fade_where_two_parts_meet_keeps_them_apart():
    fade = effects.kind("fade")
    left, right = fade.halves(fade.settle({"fade_in": 1.0, "fade_out": 1.0}), 0.5)
    assert fade.joined(left, right, 0.5) is not None
    assert fade.joined({**left, "fade_out": 0.5}, right, 0.5) is None


@pytest.fixture(scope="module")
def m(tmp_path_factory):
    return make(tmp_path_factory.mktemp("media"))


@pytest.fixture(scope="module")
def probe():
    return FFprobe()


def written(m, probe, **params):
    return project(m, probe, [{"edit": "insert", "track": "v1", "media": "white", "id": "C", "length": 30},
                              {"edit": "add_effect", "clip": "C", "kind": "transform", "params": {"opacity": 0.0}},  # black under the text
                              {"edit": "add_effect", "clip": "C", "kind": "text", "params": {"outline": 0.0, **params}}],
                   size=(320, 180))


def ink(f):
    """Where the letters are: the box around the bright pixels, as shares of the frame (left, top, right, bottom)."""
    ys, xs = np.nonzero(f > 128)
    h, w = f.shape
    return xs.min() / w, ys.min() / h, (xs.max() + 1) / w, (ys.max() + 1) / h


@needs_tools
def test_text_is_placed_where_asked(tmp_path, m, probe):
    bottom = ink(frames(render(tmp_path / "a", m, written(m, probe, text="HELLO", size=20.0)), 320, 180)[10])
    assert bottom[3] > 0.85 and bottom[1] > 0.6 and abs((bottom[0] + bottom[2]) / 2 - 0.5) < 0.03  # low, centred
    top_left = ink(frames(render(tmp_path / "b", m, written(m, probe, text="HELLO", size=20.0, place="Top", align="Left")), 320, 180)[10])
    assert top_left[0] < 0.1 and top_left[1] < 0.15 and top_left[2] < 0.7
    # 20% of the frame's height: capitals fill about 70% of a font's size
    assert 0.12 < bottom[3] - bottom[1] < 0.2


@needs_tools
def test_a_preview_shows_the_text_as_the_export_will(tmp_path, m, probe):
    p = written(m, probe, text="HELLO", size=20.0, outline=10.0, box=True, box_color="#ffffff", box_opacity=100.0)
    full = frames(render(tmp_path / "a", m, p), 320, 180)[10]
    out = tmp_path / "small.png"
    MeltRenderer(str(tmp_path / "w")).frame(p, lambda k: m[k], 10, 80, str(out))
    small = frames(str(out), 80, 45)[0]
    assert np.allclose(ink(full), ink(small), atol=0.04)  # the box, at the same place and size


@needs_tools
def test_text_fades_in_and_out(tmp_path, m, probe):
    f = frames(render(tmp_path, m, written(m, probe, text="HELLO", size=30.0, fade_in=0.5, fade_out=0.5)), 320, 180)
    brightest = f.max(axis=(1, 2))
    assert brightest[0] < 30 and brightest[15] > 220 and brightest[29] < 30
    assert 60 < brightest[7] < 200 and 60 < brightest[22] < 200


@needs_tools
def test_text_with_any_characters_is_written(tmp_path, m, probe):
    f = frames(render(tmp_path, m, written(m, probe, text='#timecode# <b>x</b> 100% "a": \\n\nsecond line', size=8.0)), 320, 180)[10]
    left, top, right, bottom = ink(f)
    assert right - left > 0.4 and bottom - top > 0.1  # two lines, wide: written as typed, not read as markup
