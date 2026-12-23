"""engine/comfyshelf_video/colour.py: a new part of a video is given the colours the video ends on. The step in
contrast and colour between the two is measured on frames that show the same thing, and taken out of the part."""
import importlib.util
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

spec = importlib.util.spec_from_file_location("colour", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_video" / "colour.py")
colour = importlib.util.module_from_spec(spec)
spec.loader.exec_module(colour)


def picture(seed: int = 0, h: int = 96, w: int = 128):
    """A picture with skin, cloth, a wall and dark and bright parts: colours that vary together, as a photograph's do."""
    r = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w]
    img = np.stack([.55 + .25 * np.sin(x / 23), .45 + .2 * np.cos(y / 17), .40 + .2 * np.sin((x + y) / 31)], -1)
    for _ in range(10):
        a, b, c, d = r.integers(0, w - 30), r.integers(0, h - 30), r.integers(8, 30), r.integers(8, 30)
        img[b:b + d, a:a + c] = r.uniform(.05, .95, 3)
    return img.clip(0, 1)


def look(frames, contrast=1.2, warm=.02, saturation=1.1):
    """Frames as Wan draws them again: more contrast, a little warmer, more colour."""
    f = (np.asarray(frames) - .5) * contrast + .5
    grey = f.mean(-1, keepdims=True)
    f = grey + (f - grey) * saturation
    return (f + np.array([warm, 0, -warm])).clip(0, 1)


def described(frames):
    y = (np.asarray(frames)[..., :3] * [.2126, .7152, .0722]).sum(-1)
    return np.array([y.mean(), y.std(), (np.asarray(frames).max(-1) - np.asarray(frames).min(-1)).mean()])


def test_the_step_measured_on_frames_that_show_the_same_thing_is_taken_out_of_every_frame():
    video_end = np.stack([picture(1), picture(2), picture(3), picture(4)])            # the video's last four frames
    true_part = np.stack([picture(k) for k in (1, 2, 3, 4, 5, 6, 7, 8, 9)])          # what the part shows, in the video's own colours
    part = look(true_part)                                                            # as it was made
    assert abs(described(part)[1] / described(true_part)[1] - 1.2) < .05             # (a fifth more contrast: what a seam showed)
    t, offset = colour.change(colour.stats(part[:4]), colour.stats(video_end))
    fixed = colour.apply(part, t, offset)
    for k in range(len(part)):  # every frame, the ones never measured too: back to within a hundredth
        assert np.abs(fixed[k] - true_part[k]).mean() < .01, k
        assert np.abs(part[k] - true_part[k]).mean() > .04
    assert np.allclose(described(fixed[:4]), described(video_end), atol=.004)


def test_a_part_made_from_the_last_frame_alone_is_measured_on_its_first_new_frames():
    """No frame shows the same moment twice: the part's first new frames are a quarter of a second after the last
    frame, with a little moved. The change still takes the step out, to within what moved."""
    last = picture(5)[None]
    moved = [np.roll(picture(5), k, axis=1) for k in (1, 2, 3, 4)]   # the same scene, sliding sideways
    later = [np.roll(picture(5), 40, axis=1), np.roll(picture(5), 60, axis=0)]
    part = look(np.stack([*moved, *later]))
    t, offset = colour.change(colour.stats(part[:4]), colour.stats(last))
    fixed = colour.apply(part, t, offset)
    assert np.allclose(described(fixed[0]), described(last[0]), atol=.01)
    assert np.allclose(described(fixed[-1]), described(np.roll(picture(5), 60, axis=0)), atol=.01)   # and the later frames with it


def test_strength_is_how_much_of_the_change_and_none_changes_nothing():
    a, b = np.stack([picture(1)]), look(np.stack([picture(1)]))
    whole = colour.apply(b, *colour.change(colour.stats(b), colour.stats(a)))
    half = colour.apply(b, *colour.change(colour.stats(b), colour.stats(a), .5))
    none = colour.apply(b, *colour.change(colour.stats(b), colour.stats(a), 0))
    assert np.allclose(none, b) and np.abs(half - (b + whole) / 2).max() < .02
    assert np.abs(whole - a).mean() < .01


def test_frames_with_nothing_to_measure_change_nothing():
    """A fade to black, a flat frame: no colours to tell a look from. The part is left as it was made, rather than
    stretched without end."""
    flat, real = np.full((2, 32, 32, 3), .3), np.stack([picture(1)])
    for part, video in ((flat, real), (real, flat), (real * .01, real)):
        t, offset = colour.change(colour.stats(part), colour.stats(video))
        assert np.allclose(t, np.eye(3)) and np.allclose(offset, 0)
