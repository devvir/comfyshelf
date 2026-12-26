"""Freeze frame: a held frame put in at a point of a clip, what moves, what it keeps, and what it refuses."""
from fractions import Fraction

import numpy as np
import pytest
from conftest import STILL, TEN_SECONDS
from media import frames, make, needs_tools, sound
from test_adapters import project, render

from reel.adapters.ffmpeg import FFprobe

from reel.domain.edits.add_effect import AddEffect
from reel.domain.edits.add_transition import AddTransition
from reel.domain.edits.freeze import Freeze
from reel.domain.edits.insert import Insert
from reel.domain.edits.join import Join
from reel.domain.edits.reverse import Reverse
from reel.domain.edits.speed import SetSpeed
from reel.domain.edits.split import Split
from reel.domain.edits.trim import Trim
from reel.domain.errors import EditError
from test_domain_edits import spans, two_clips


def test_a_held_frame_goes_in_before_the_frame_and_the_rest_plays_on_later(empty, ids):
    p = two_clips(empty, ids)
    p = Freeze("A", 20, id="H").apply(p, ids)
    assert spans(p) == [("A", 0, 20), ("H", 20, 80), ("clip1", 80, 120), ("B", 120, 180)]
    held = p.track("v1").clip("H")
    assert held.held and held.source_in == Fraction(20, 30) and held.length == 60  # two seconds of the frame at 20
    assert p.track("v1").clip("clip1").source_in == Fraction(20, 30)               # which then plays


def test_a_frame_held_at_the_clip_start_or_for_a_given_length(empty, ids):
    p = Freeze("A", 0, length=15, id="H").apply(two_clips(empty, ids), ids)
    assert spans(p) == [("H", 0, 15), ("A", 15, 75), ("B", 75, 135)]


def test_a_reversed_clip_holds_the_frame_it_shows(empty, ids):
    p = Reverse("A").apply(Insert("v1", "a.mp4", TEN_SECONDS, length=60, id="A").apply(empty, ids), ids)
    p = Freeze("A", 10, id="H").apply(p, ids)
    assert p.track("v1").clip("H").source_in == Fraction(49, 30)  # backwards from 2 s: frame 10 shows 1.63 s
    assert not p.track("v1").clip("H").reversed


def test_a_held_frame_keeps_the_look_and_not_the_fades_or_the_movement(empty, ids):
    p = Insert("v1", "a.mp4", TEN_SECONDS, length=60, id="A").apply(empty, ids)
    p = AddEffect("A", "color", {"saturation": 0.0}, id="E1").apply(p, ids)
    p = AddEffect("A", "fade", {"fade_in": 1.0, "fade_out": 1.0}, id="E2").apply(p, ids)
    p = AddEffect("A", "transform", {"scale": 100.0, "move": True, "end_scale": 200.0}, id="E3").apply(p, ids)
    p = Freeze("A", 30, id="H").apply(p, ids)
    fx = {e.id: e.params for e in p.track("v1").clip("H").effects}
    assert fx["E1"]["saturation"] == 0.0
    assert (fx["E2"]["fade_in"], fx["E2"]["fade_out"]) == (0.0, 0.0)
    assert not fx["E3"]["move"] and fx["E3"]["scale"] == 150.0  # the size at that moment, still


def test_a_held_frame_is_lengthened_by_its_edge_and_its_parts_join_back(empty, ids):
    p = Freeze("A", 20, id="H").apply(two_clips(empty, ids), ids)
    p = Trim("H", "end", 110, ripple=True).apply(p, ids)  # what follows moves
    assert spans(p)[1] == ("H", 20, 110) and p.track("v1").clip("H").source_in == Fraction(20, 30)
    p = Split("H", 50, id="H2").apply(p, ids)
    assert p.track("v1").clip("H2").source_in == Fraction(20, 30)
    assert spans(Join("H", "H2").apply(p, ids))[1] == ("H", 20, 110)


def test_what_a_held_frame_refuses(empty, ids):
    p = Freeze("A", 20, id="H").apply(two_clips(empty, ids), ids)
    with pytest.raises(EditError, match="has no speed"):
        SetSpeed("H", Fraction(2)).apply(p, ids)
    with pytest.raises(EditError, match="cannot be reversed"):
        Reverse("H").apply(p, ids)
    with pytest.raises(EditError, match="already held"):
        Freeze("H", 30).apply(p, ids)
    with pytest.raises(EditError, match="inside the clip"):
        Freeze("A", 25).apply(p, ids)
    still = Insert("v1", "p.png", STILL, id="P").apply(empty, ids)
    with pytest.raises(EditError, match="already still"):
        Freeze("P", 5).apply(still, ids)
    t = AddTransition("A", "B", 10, id="X").apply(two_clips(empty, ids), ids)
    with pytest.raises(EditError, match="inside a transition"):
        Freeze("B", t.track("v1").clip("B").start + 3).apply(t, ids)
    b = t.track("v1").clip("B").start
    after = spans(Freeze("B", b + 10, id="H").apply(t, ids))  # just after it
    assert after[1] == ("B", b, b + 10) and after[2] == ("H", b + 10, b + 70)


# rendered

@pytest.fixture(scope="module")
def m(tmp_path_factory):
    return make(tmp_path_factory.mktemp("media"))


@needs_tools
def test_a_held_frame_renders_still_and_silent_then_the_clip_plays_on(tmp_path, m):
    p = project(m, FFprobe(), [{"edit": "insert", "track": "v1", "media": "gray", "id": "G", "length": 30},
                               {"edit": "insert", "track": "v1", "media": "ramp", "id": "C", "length": 60},
                               {"edit": "freeze", "clip": "C", "at": 50, "length": 40, "id": "H"},
                               {"edit": "trim", "clip": "H", "edge": "end", "to": 160, "ripple": True}])  # past the ramp's end
    out = render(tmp_path, m, p)
    level = frames(out).mean(axis=(1, 2))
    held = level[50:160]
    assert held.max() - held.min() < 0.3                         # one frame, held for longer than the ramp itself
    assert abs(level[160] - held.mean()) < 0.3                  # the frame that was held, now playing
    assert level[161] > level[160] + 0.6 and level[49] < held.mean() - 0.6
    a = sound(out)
    per_frame = 48000 // 30
    loud = lambda f0, f1: np.abs(a[f0 * per_frame:f1 * per_frame]).mean()
    assert loud(5, 25) > 0.01 and loud(55, 155) < 1e-4          # the grey clip has a tone; the hold is silent
