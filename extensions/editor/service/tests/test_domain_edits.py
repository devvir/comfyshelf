"""Every edit, on a 30 fps project: what it changes, what it leaves alone, and what it refuses."""
from fractions import Fraction

import pytest
from conftest import MUSIC, SILENT, STILL, TEN_SECONDS

from reel.domain.edits.add_effect import AddEffect
from reel.domain.edits.add_track import AddTrack
from reel.domain.edits.add_transition import AddTransition
from reel.domain.edits.delete import Delete
from reel.domain.edits.insert import Insert
from reel.domain.edits.join import Join
from reel.domain.edits.move import Move
from reel.domain.edits.overwrite import Overwrite
from reel.domain.edits.remove_transition import RemoveTransition
from reel.domain.edits.replace_source import ReplaceSource
from reel.domain.edits.reverse import Reverse
from reel.domain.edits.set_effect import SetEffect
from reel.domain.edits.set_format import SetFormat
from reel.domain.edits.set_transition import SetTransition
from reel.domain.edits.speed import SetSpeed
from reel.domain.edits.split import Split
from reel.domain.edits.split_many import SplitMany
from reel.domain.edits.trim import Trim
from reel.domain.errors import EditError


def spans(project, track="v1"):
    return [(c.id, c.start, c.end) for c in project.track(track).clips]


def two_clips(empty, ids, length=60):
    p = Insert("v1", "a.mp4", TEN_SECONDS, length=length, id="A").apply(empty, ids)
    return Insert("v1", "b.mp4", TEN_SECONDS, length=length, id="B").apply(p, ids)


def test_insert_appends_the_whole_source_and_pushes_later_clips(empty, ids):
    p = Insert("v1", "a.mp4", TEN_SECONDS, id="A").apply(empty, ids)
    assert spans(p) == [("A", 0, 300)]
    p = Insert("v1", "b.mp4", TEN_SECONDS, length=30, at=0, id="B").apply(p, ids)
    assert spans(p) == [("B", 0, 30), ("A", 30, 330)]


def test_insert_inside_a_clip_splits_it_and_the_parts_keep_their_source(empty, ids):
    p = Insert("v1", "a.mp4", TEN_SECONDS, id="A").apply(empty, ids)
    p = Insert("v1", "b.mp4", TEN_SECONDS, length=15, at=100, id="B").apply(p, ids)
    assert spans(p) == [("A", 0, 100), ("B", 100, 115), ("clip1", 115, 315)]
    assert p.track("v1").clip("clip1").source_in == Fraction(100, 30)


def test_a_clip_cannot_read_past_its_source_or_go_on_the_wrong_track(empty, ids):
    with pytest.raises(EditError, match="past the end of its source"):
        Insert("v1", "a.mp4", TEN_SECONDS, length=301).apply(empty, ids)
    with pytest.raises(EditError, match="nothing left"):
        Insert("v1", "a.mp4", TEN_SECONDS, source_in=Fraction(10)).apply(empty, ids)
    with pytest.raises(EditError, match="audio track"):
        Insert("v1", "m.mp3", MUSIC).apply(empty, ids)
    with pytest.raises(EditError, match="no sound"):
        Insert("a1", "s.mp4", SILENT).apply(empty, ids)
    assert spans(Insert("a1", "m.mp3", MUSIC, length=30, id="M").apply(empty, ids), "a1") == [("M", 0, 30)]


def test_a_still_image_lasts_five_seconds_unless_told(empty, ids):
    assert spans(Insert("v1", "i.png", STILL).apply(empty, ids)) == [("clip1", 0, 150)]
    assert spans(Insert("v1", "i.png", STILL, length=1000).apply(empty, ids)) == [("clip2", 0, 1000)]


def test_overwrite_covers_without_moving_anything(empty, ids):
    p = Insert("v1", "a.mp4", TEN_SECONDS, id="A").apply(empty, ids)
    p = Overwrite("v1", "b.mp4", TEN_SECONDS, length=30, at=100, id="B").apply(p, ids)
    (_, a, b), (_, s, e), (rest, r0, r1) = spans(p)
    assert (a, b, s, e, r0, r1) == (0, 100, 100, 130, 130, 300)
    assert p.track("v1").clip(rest).source_in == Fraction(130, 30)


def test_split_and_join_give_back_the_same_clip(empty, ids):
    p = Insert("v1", "a.mp4", TEN_SECONDS, id="A").apply(empty, ids)
    p = AddEffect("A", "fade", {"fade_in": 1.0, "fade_out": 2.0}, id="f").apply(p, ids)
    s = Split("A", 120, id="A2").apply(p, ids)
    a, b = s.track("v1").clips
    assert (a.length, b.start, b.source_in) == (120, 120, Fraction(4))
    assert (a.effects[0].params["fade_out"], b.effects[0].params["fade_in"]) == (0.0, 0.0)  # each half keeps its own end's fade
    assert Join("A", "A2").apply(s, ids) == p
    with pytest.raises(EditError, match="inside it"):
        Split("A", 0).apply(p, ids)


def test_a_reversed_clip_splits_so_each_part_shows_what_it_showed(empty, ids):
    p = Reverse("A").apply(Insert("v1", "a.mp4", TEN_SECONDS, length=90, source_in=Fraction(1), id="A").apply(empty, ids), ids)
    s = Split("A", 30, id="A2").apply(p, ids)
    first, second = s.track("v1").clips
    # the clip plays source 4 s down to 1 s: its first second on the track is source 4 s to 3 s
    assert (first.source_in, first.source_out(p.rate)) == (Fraction(3), Fraction(4))
    assert (second.source_in, second.source_out(p.rate)) == (Fraction(1), Fraction(3))
    assert Join("A", "A2").apply(s, ids) == p


def test_split_many_cuts_at_each_shot(empty, ids):
    p = Insert("v1", "a.mp4", TEN_SECONDS, id="A").apply(empty, ids)
    p = SplitMany("A", (90, 30, 0, 300, 90)).apply(p, ids)
    assert [(s, e) for _, s, e in spans(p)] == [(0, 30), (30, 90), (90, 300)]


def test_trim_without_ripple_leaves_a_gap_or_stops_at_the_neighbour(empty, ids):
    p = two_clips(empty, ids)
    q = Trim("A", "end", 40).apply(p, ids)
    assert spans(q) == [("A", 0, 40), ("B", 60, 120)]
    with pytest.raises(EditError, match="overlap"):
        Trim("A", "end", 80).apply(p, ids)
    q = Trim("B", "start", 90).apply(p, ids)
    assert spans(q)[1] == ("B", 90, 120) and q.track("v1").clip("B").source_in == 1


def test_trim_with_ripple_moves_what_follows(empty, ids):
    p = two_clips(empty, ids)
    assert spans(Trim("A", "end", 90, ripple=True).apply(p, ids)) == [("A", 0, 90), ("B", 90, 150)]
    q = Trim("A", "start", 30, ripple=True).apply(p, ids)  # the clip stays at 0 and loses its first second
    assert spans(q) == [("A", 0, 30), ("B", 30, 90)] and q.track("v1").clip("A").source_in == 1


def test_delete_with_ripple_closes_the_gap(empty, ids):
    p = Insert("v1", "c.mp4", TEN_SECONDS, length=30, id="C").apply(two_clips(empty, ids), ids)
    assert spans(Delete(("B",)).apply(p, ids)) == [("A", 0, 60), ("C", 120, 150)]
    assert spans(Delete(("B",), ripple=True).apply(p, ids)) == [("A", 0, 60), ("C", 60, 90)]
    assert spans(Delete(("A", "C"), ripple=True).apply(p, ids)) == [("B", 0, 60)]


def test_move_needs_room_and_the_right_kind_of_track(empty, ids):
    p = AddTrack("video", id="v2").apply(two_clips(empty, ids), ids)
    assert spans(Move("A", 10, track="v2").apply(p, ids), "v2") == [("A", 10, 70)]
    with pytest.raises(EditError, match="overlap"):
        Move("A", 30).apply(p, ids)
    with pytest.raises(EditError, match="no sound"):
        Move("S", 0, track="a1").apply(Insert("v1", "s.mp4", SILENT, id="S").apply(empty, ids), ids)


def test_speed_keeps_the_source_part_and_changes_the_length(empty, ids):
    p = two_clips(empty, ids)
    q = SetSpeed("A", Fraction(2)).apply(p, ids)
    assert spans(q) == [("A", 0, 30), ("B", 30, 90)]
    q = SetSpeed("A", Fraction(1, 2)).apply(p, ids)
    assert spans(q) == [("A", 0, 120), ("B", 120, 180)] and q.track("v1").clip("A").span(p.rate) == 2
    with pytest.raises(EditError, match="above zero"):
        SetSpeed("A", Fraction(0)).apply(p, ids)


def test_transitions_overlap_the_clips_and_undo_cleanly(empty, ids):
    p = two_clips(empty, ids)
    t = AddTransition("A", "B", 15, id="t").apply(p, ids)
    assert spans(t) == [("A", 0, 60), ("B", 45, 105)]
    longer = SetTransition("t", length=30).apply(t, ids)
    assert spans(longer)[1] == ("B", 30, 90)
    assert RemoveTransition("t").apply(t, ids) == p
    with pytest.raises(EditError, match="longer than either"):
        AddTransition("A", "B", 61).apply(p, ids)
    with pytest.raises(EditError, match="right after it"):
        AddTransition("B", "A", 10).apply(p, ids)
    with pytest.raises(EditError, match="Trim with ripple"):
        Trim("A", "end", 50).apply(t, ids)
    rippled = Trim("A", "end", 50, ripple=True).apply(t, ids)
    assert spans(rippled) == [("A", 0, 50), ("B", 35, 95)]


def test_replace_keeps_the_place_and_drops_effects_that_no_longer_apply(empty, ids):
    p = AddEffect("A", "volume", {"gain_db": -6.0}).apply(Insert("v1", "a.mp4", TEN_SECONDS, length=60, id="A").apply(empty, ids), ids)
    q = ReplaceSource("A", "s.mp4", SILENT, source_in=Fraction(2)).apply(p, ids)
    c = q.track("v1").clip("A")
    assert (c.media, c.start, c.length, c.source_in, c.effects) == ("s.mp4", 0, 60, 2, ())
    with pytest.raises(EditError, match="past the end"):
        ReplaceSource("A", "s.mp4", SILENT, source_in=Fraction(9)).apply(p, ids)


def test_effects_are_checked_against_their_kind_and_the_clip(empty, ids):
    p = Insert("v1", "a.mp4", TEN_SECONDS, length=60, id="A").apply(empty, ids)
    p = AddEffect("A", "color", {"saturation": 0.0}, id="c").apply(p, ids)
    assert dict(p.track("v1").clip("A").effects[0].params) == {"brightness": 0.0, "contrast": 1.0, "saturation": 0.0, "gamma": 1.0, "hue": 0.0}
    p = SetEffect("A", "c", {"contrast": 1.5}).apply(p, ids)
    assert p.track("v1").clip("A").effects[0].params["saturation"] == 0.0
    with pytest.raises(EditError, match="between"):
        SetEffect("A", "c", {"contrast": 9.0}).apply(p, ids)
    with pytest.raises(EditError, match="no setting"):
        AddEffect("A", "color", {"sparkle": 1.0}).apply(p, ids)
    with pytest.raises(EditError, match="has none"):
        AddEffect("M", "color").apply(Insert("a1", "m.mp3", MUSIC, length=30, id="M").apply(p, ids), ids)


def test_a_new_frame_rate_keeps_times_and_cuts_together(empty, ids):
    p = AddTransition("A", "B", 15, id="t").apply(two_clips(empty, ids), ids)
    q = SetFormat(rate=Fraction(24)).apply(p, ids)
    assert spans(q) == [("A", 0, 48), ("B", 36, 84)]
    assert q.track("v1").transitions[0].length == 12
    ntsc = SetFormat(rate=Fraction(30000, 1001)).apply(p, ids)
    a, b = ntsc.track("v1").clips
    assert b.start == a.end - ntsc.track("v1").transitions[0].length


def test_ids_given_by_the_caller_must_be_unique(empty, ids):
    p = Insert("v1", "a.mp4", TEN_SECONDS, length=30, id="A").apply(empty, ids)
    with pytest.raises(EditError, match="same id"):
        Insert("v1", "b.mp4", TEN_SECONDS, length=30, id="A").apply(p, ids)
