"""Arranging clips: pasted, moved together, muted, their sound on a track of its own; and plain colours with a title on."""
from dataclasses import replace

import numpy as np
import pytest
from conftest import MUSIC, SILENT, TEN_SECONDS
from media import frames, make, needs_tools, sound
from test_adapters import project, render
from test_domain_edits import spans, two_clips

from reel.adapters.ffmpeg import FFprobe
from reel.domain import codec
from reel.domain.edits.add_effect import AddEffect
from reel.domain.edits.add_transition import AddTransition
from reel.domain.edits.insert import Insert
from reel.domain.edits.paste import Copied, Paste
from reel.domain.edits.separate_sound import SeparateSound
from reel.domain.edits.shift import Shift
from reel.domain.edits.silence import Silence
from reel.domain.errors import EditError


def test_copies_keep_their_distance_speed_and_effects(empty, ids):
    p = AddEffect("B", "volume", {"gain_db": -6.0}).apply(two_clips(empty, ids), ids)
    p = Insert("a1", "m.mp3", MUSIC, length=30, at=70, id="M").apply(p, ids)
    copied = tuple(Copied(t.id, c) for t in p.tracks for c in t.clips if c.id in ("B", "M"))
    q = Paste(copied, 200).apply(p, ids)
    assert [x[1:] for x in spans(q)] == [(0, 60), (60, 120), (200, 260)] and [x[1:] for x in spans(q, "a1")] == [(70, 100), (210, 240)]
    new = q.track("v1").clips[-1]
    assert new.id != "B" and new.effects[0].params == {"gain_db": -6.0} and new.effects[0].id != p.track("v1").clip("B").effects[0].id


def test_what_is_in_the_way_of_a_copy_makes_room(empty, ids):
    p = two_clips(empty, ids)
    a = p.track("v1").clip("A")
    q = Paste((Copied("v1", replace(a, id="new")),), 30).apply(p, ids)
    assert [x[1:] for x in spans(q)] == [(0, 30), (30, 90), (90, 120), (120, 180)] and spans(q)[1][0] == "new"
    # copied before it was deleted, and two that were blended into each other: one after the other
    gone = AddTransition("A", "B", 10).apply(p, ids)
    both = tuple(Copied("v1", c) for c in gone.track("v1").clips)
    assert [x[1:] for x in spans(Paste(both, 0).apply(empty, ids))] == [(0, 60), (60, 120)]
    with pytest.raises(EditError, match="Nothing was copied"):
        Paste(()).apply(p, ids)


def test_a_paste_survives_as_plain_data(empty, ids):
    p = two_clips(empty, ids)
    edit = Paste((Copied("v1", p.track("v1").clip("A")),), 5)
    assert codec.edit_from_data(codec.edit_to_data(edit)) == edit
    old = codec.encode(p.track("v1").clip("A"))
    old.pop("silent")  # as copied, or saved, before a clip could be silent
    assert codec.edit_from_data({"edit": "paste", "clips": [{"track": "v1", "clip": old}], "at": 5}) == edit


def test_several_clips_move_together(empty, ids):
    p = AddTransition("A", "B", 10).apply(two_clips(empty, ids), ids)
    p = Insert("v1", "c.mp4", TEN_SECONDS, length=30, id="C").apply(p, ids)
    q = Shift(("A", "B"), 5 + 0).apply(Shift(("C",), 50).apply(p, ids), ids)
    assert spans(q) == [("A", 5, 65), ("B", 55, 115), ("C", 160, 190)] and len(q.track("v1").transitions) == 1
    assert Shift(("B", "C"), 60).apply(p, ids).track("v1").transitions == ()  # the one it was blended with stayed
    for clips, by in ((("A",), -1), (("A",), 20), ((), 5), (("X",), 5)):
        with pytest.raises(EditError):
            Shift(clips, by).apply(two_clips(empty, ids), ids)


def test_a_clips_sound_goes_on_a_track_with_room(empty, ids):
    p = AddEffect("A", "color").apply(AddEffect("A", "volume", {"gain_db": 3.0}).apply(two_clips(empty, ids), ids), ids)
    q = SeparateSound("A", id="S").apply(p, ids)
    assert spans(q, "a1") == [("S", 0, 60)] and q.track("v1").clip("A").silent and not q.track("a1").clip("S").silent
    assert [e.kind for e in q.track("a1").clip("S").effects] == ["volume"]
    q = Insert("a1", "m.mp3", MUSIC, length=30, at=60, id="M").apply(q, ids)  # in the way of the next one's
    q = SeparateSound("B", id="T").apply(q, ids)
    assert [(t.kind, len(t.clips)) for t in q.tracks] == [("video", 2), ("audio", 2), ("audio", 1)]
    with pytest.raises(EditError, match="no sound"):
        SeparateSound("A").apply(q, ids)
    assert not Silence("A", False).apply(q, ids).track("v1").clip("A").silent
    with pytest.raises(EditError, match="no sound"):
        Silence("Z").apply(Insert("v1", "s.mp4", SILENT, id="Z").apply(empty, ids), ids)


@needs_tools
def test_a_title_on_a_track_above_shows_what_is_under_it(tmp_path):
    m, probe = make(tmp_path), FFprobe()
    p = project(m, probe, [{"edit": "insert", "track": "v1", "media": "white", "id": "W", "length": 20},
                           {"edit": "add_effect", "clip": "W", "kind": "transform", "params": {"opacity": 50.0}},
                           {"edit": "add_track", "kind": "video", "id": "v2"},
                           {"edit": "insert", "track": "v2", "media": "color:#00000000", "facts": {"kind": "image", "duration": None, "rate": None}, "at": 5, "length": 10, "id": "T"},
                           {"edit": "add_effect", "clip": "T", "kind": "text", "params": {"text": "Title", "size": 40.0}},
                           {"edit": "insert", "track": "v2", "media": "color:#ffffff", "facts": {"kind": "image", "duration": None, "rate": None}, "at": 15, "length": 5, "id": "P"}],
                size=(320, 180))
    f = frames(render(tmp_path, m, p), 320, 180)
    assert 100 < np.median(f[0]) < 160 and abs(np.median(f[10]) - np.median(f[0])) < 4  # what is under it, all the same
    assert np.max(np.abs(f[10].astype(int) - f[0])) > 80 and np.median(f[17]) > 240


@needs_tools
def test_a_muted_clip_makes_no_sound(tmp_path):
    m, probe = make(tmp_path), FFprobe()
    media = next(k for k in m if probe.probe(m[k]).has_audio and probe.probe(m[k]).has_video)
    edits = [{"edit": "insert", "track": "v1", "media": media, "id": "A", "length": 20}]
    loud = lambda es: float(np.abs(sound(render(tmp_path, m, project(m, probe, es)))).max())  # noqa: E731
    assert loud(edits) > 0.01 and loud([*edits, {"edit": "silence", "clip": "A"}]) < 0.001
