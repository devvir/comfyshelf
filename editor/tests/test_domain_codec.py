"""The plain form of projects and edits, and a long random run of edits that must always leave a valid project."""
import json
import random
from fractions import Fraction

import pytest
from conftest import MUSIC, STILL, TEN_SECONDS

from reel.domain import codec
from reel.domain.edits import EDITS
from reel.domain.errors import EditError
from reel.domain.history import Document


def test_an_edit_round_trips_and_a_bad_one_says_what_is_wrong():
    e = codec.edit_from_data({"edit": "speed", "clip": "c1", "speed": "1/3"})
    assert e.speed == Fraction(1, 3) and codec.edit_from_data(json.loads(json.dumps(codec.edit_to_data(e)))) == e
    ins = codec.edit_from_data({"edit": "insert", "track": "v1", "media": "m", "facts": codec.encode(TEN_SECONDS), "at": 5})
    assert ins.facts == TEN_SECONDS
    with pytest.raises(EditError, match="no edit called"):
        codec.edit_from_data({"edit": "explode"})
    with pytest.raises(EditError, match="not well formed"):
        codec.edit_from_data({"edit": "split", "clip": "c1", "at": "soon"})
    with pytest.raises(EditError, match="not well formed"):
        codec.edit_from_data({"edit": "split", "clip": "c1", "at": 3, "extra": 1})


def random_edit(r: random.Random, p):
    clips = [c for t in p.tracks for c in t.clips]
    pairs = [(a, b) for t in p.tracks for a, b in zip(t.clips, t.clips[1:]) if b.start == a.end]
    transitions = [x for t in p.tracks for x in t.transitions]
    c = r.choice(clips) if clips else None
    track = r.choice(p.tracks)
    choice = r.randrange(16)
    if choice < 3 or not c:
        facts, media = (MUSIC, "m.mp3") if track.kind == "audio" else r.choice([(TEN_SECONDS, "a.mp4"), (STILL, "i.png")])
        name = "insert" if choice != 1 else "overwrite"
        return {"edit": name, "track": track.id, "media": media, "facts": codec.encode(facts), "length": r.randint(1, 200),
                "source_in": f"{r.randint(0, 120)}/30", "at": r.randint(0, max(1, track.end))}
    frame = r.randint(c.start, c.end)
    return r.choice([
        {"edit": "split", "clip": c.id, "at": frame},
        {"edit": "trim", "clip": c.id, "edge": r.choice(["start", "end"]), "to": frame + r.randint(-40, 40), "ripple": r.random() < .5},
        {"edit": "delete", "clips": [c.id], "ripple": r.random() < .5},
        {"edit": "move", "clip": c.id, "start": r.randint(0, 600)},
        {"edit": "speed", "clip": c.id, "speed": r.choice(["1/2", "2", "3/2", "1/3"]), "ripple": r.random() < .7},
        {"edit": "reverse", "clip": c.id},
        {"edit": "add_effect", "clip": c.id, "kind": r.choice(["color", "fade", "volume"]), "params": {}},
        {"edit": "add_transition", "left": pairs[0][0].id, "right": pairs[0][1].id, "length": r.randint(1, 30)} if pairs else {"edit": "reverse", "clip": c.id},
        {"edit": "remove_transition", "transition": transitions[0].id} if transitions else {"edit": "reverse", "clip": c.id},
        {"edit": "set_format", "rate": r.choice(["24", "30", "30000/1001", "25"])},
        {"edit": "join", "left": pairs[0][0].id, "right": pairs[0][1].id} if pairs else {"edit": "reverse", "clip": c.id},
        {"edit": "split_many", "clip": c.id, "at": [r.randint(c.start, c.end) for _ in range(3)]},
    ])


@pytest.mark.parametrize("seed", range(6))
def test_any_sequence_of_edits_leaves_a_valid_project_that_round_trips(empty, ids, seed):
    r = random.Random(seed)
    d, applied, refused = Document(empty), 0, 0
    for _ in range(400):
        data = random_edit(r, d.project)
        try:
            d = d.apply([codec.edit_from_data(data)], ids)
            applied += 1
        except EditError:
            refused += 1
            continue
        stored = json.loads(json.dumps(codec.project_to_data(d.project)))
        assert codec.project_from_data(stored) == d.project
    while d.can_undo:
        d = d.undo()
    assert d.project == empty and applied > 150, (applied, refused)


def test_every_edit_names_itself_and_has_a_label():
    for name, cls in EDITS.items():
        assert cls.name == name and cls.label
