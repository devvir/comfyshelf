"""Transform: what it does to the picture, measured on renders, and how a movement survives a split and a join."""
import subprocess

import numpy as np
import pytest
from media import frames, make, needs_tools
from test_adapters import project, render

from reel.adapters.ffmpeg import FFprobe
from reel.adapters.mlt.render import MeltRenderer
from reel.domain import effects

T = effects.kind("transform")


def settings(**given):
    return T.settle(given)


# the settings, without rendering

def test_a_split_movement_moves_through_each_share_and_joins_back_whole():
    p = settings(scale=100.0, x=-40.0, move=True, end_scale=50.0, end_x=40.0)
    left, right = T.halves(p, 0.25)
    assert (left["scale"], left["end_scale"], left["x"], left["end_x"]) == (100.0, 87.5, -40.0, -20.0)
    assert (right["scale"], right["end_scale"], right["x"], right["end_x"]) == (87.5, 50.0, -20.0, 40.0)
    assert T.joined(left, right, 0.25) == p


def test_parts_that_do_not_make_one_straight_movement_do_not_join():
    left, right = T.halves(settings(move=True, end_x=50.0), 0.5)
    assert T.joined(left, {**right, "end_x": 90.0}, 0.5) is None       # bends at the cut
    assert T.joined(left, {**right, "crop_top": 10.0}, 0.5) is None    # crops differ
    still = settings(scale=50.0)
    assert T.halves(still, 0.3) == (still, still) and T.joined(still, still, 0.3) == still


def test_a_movement_split_into_a_still_part_says_it_does_not_move():
    left, right = T.halves(settings(move=True, end_rotation=90.0, rotation=90.0), 0.5)
    assert not left["move"] and not right["move"]


# rendered

@pytest.fixture(scope="module")
def m(tmp_path_factory):
    return make(tmp_path_factory.mktemp("media"))


@pytest.fixture(scope="module")
def probe():
    return FFprobe()


def one(m, probe, media, **params):
    return project(m, probe, [{"edit": "insert", "track": "v1", "media": media, "id": "C", "length": 24},
                              {"edit": "add_effect", "clip": "C", "kind": "transform", "params": params}])


def shown(tmp_path, m, p):
    return frames(render(tmp_path, m, p))


def at(f, x, y, r=2):  # the mean level around a point
    return f[y - r:y + r, x - r:x + r].mean()


@needs_tools
def test_a_smaller_picture_leaves_the_rest_black_on_one_track(tmp_path, m, probe):
    f = shown(tmp_path, m, one(m, probe, "white", scale=50.0))[5]
    assert at(f, 32, 24) > 240 and at(f, 4, 4) < 20 and at(f, 12, 24) < 20 and at(f, 20, 24) > 240


@needs_tools
def test_picture_in_picture_shows_the_track_underneath_around_the_smaller_picture(tmp_path, m, probe):
    p = project(m, probe, [{"edit": "add_track", "kind": "video", "id": "v2"},
                           {"edit": "insert", "track": "v1", "media": "gray", "id": "B", "length": 24},
                           {"edit": "insert", "track": "v2", "media": "white", "id": "C", "length": 24, "at": 0},
                           {"edit": "add_effect", "clip": "C", "kind": "transform", "params": {"scale": 25.0, "x": 25.0, "y": -25.0}}])
    f = shown(tmp_path, m, p)[5]
    # a 16 by 12 picture centred at (48, 12), the grey video all around it
    assert at(f, 48, 12) > 245 and 190 < at(f, 20, 30) < 215 and 190 < at(f, 48, 36) < 215

    # the same at a preview's smaller size: positions scale with it
    out = tmp_path / "small.png"
    MeltRenderer(str(tmp_path / "w2")).frame(p, lambda k: m[k], 5, 32, str(out))
    small = frames(str(out), 32, 24)[0]
    assert at(small, 24, 6, 1) > 245 and 190 < at(small, 10, 15, 1) < 215


@needs_tools
def test_opacity_and_crop(tmp_path, m, probe):
    half = shown(tmp_path / "a", m, one(m, probe, "white", opacity=50.0))[5]
    assert 110 < half.mean() < 145
    cropped = shown(tmp_path / "b", m, one(m, probe, "white", crop_left=40.0, crop_top=25.0))[5]
    assert at(cropped, 8, 30) < 20 and at(cropped, 48, 6) < 20 and at(cropped, 48, 30) > 240


@needs_tools
def test_a_quarter_turn_puts_the_left_edge_at_the_top(tmp_path, m, probe):
    f = shown(tmp_path, m, one(m, probe, "grad", rotation=90.0))[5]
    assert f[2:8, 28:36].mean() < f[40:46, 28:36].mean() - 60  # the dark left edge is now at the top
    assert at(f, 2, 24) < 20                                  # and the sides, outside the turned picture, are black


@needs_tools
def test_a_movement_runs_over_the_clip_and_a_split_leaves_it_unchanged(tmp_path, m, probe):
    edits = [{"edit": "insert", "track": "v1", "media": "white", "id": "C", "length": 24},
             {"edit": "add_effect", "clip": "C", "kind": "transform", "params": {"opacity": 0.0, "move": True, "end_opacity": 100.0}}]
    whole = shown(tmp_path / "a", m, project(m, probe, edits)).mean(axis=(1, 2))
    assert whole[0] < 15 and whole[23] > 240 and 100 < whole[12] < 155
    assert all(b >= a - 2 for a, b in zip(whole, whole[1:]))  # steadily brighter
    split = shown(tmp_path / "b", m, project(m, probe, edits + [{"edit": "split", "clip": "C", "at": 9}])).mean(axis=(1, 2))
    assert np.abs(split - whole).max() <= 2
