from fractions import Fraction

import pytest
from conftest import TEN_SECONDS

from reel.domain.edits.add_transition import AddTransition
from reel.domain.edits.insert import Insert
from reel.domain.edits.split import Split
from reel.domain.errors import EditError
from reel.domain.history import Document


def test_undo_and_redo_walk_the_steps(empty, ids):
    d = Document(empty)
    d1 = d.apply([Insert("v1", "a.mp4", TEN_SECONDS, id="A")], ids)
    d2 = d1.apply([Split("A", 30, id="A2")], ids)
    assert (d2.can_undo, d2.can_redo, d2.revision) == ("Split", None, 2)
    back = d2.undo()
    assert back.project == d1.project and back.can_redo == "Split"
    assert back.redo().project == d2.project
    assert back.undo().project == empty
    with pytest.raises(EditError, match="nothing to undo"):
        d.undo()
    assert back.apply([Split("A", 60, id="X")], ids).can_redo is None  # a new step drops what redo held


def test_a_batch_is_one_step_and_all_or_nothing(empty, ids):
    d = Document(empty)
    both = d.apply([Insert("v1", "a.mp4", TEN_SECONDS, length=60, id="A"), Insert("v1", "b.mp4", TEN_SECONDS, length=60, id="B"),
                    AddTransition("A", "B", 10)], ids, label="Merge")
    assert len(both.past) == 1 and both.can_undo == "Merge" and both.undo().project == empty
    with pytest.raises(EditError):
        d.apply([Insert("v1", "a.mp4", TEN_SECONDS, length=60, id="A"), Split("A", 0)], ids)
    assert d.project == empty


def test_rates_and_lengths_stay_exact(empty, ids):
    from reel.domain.edits.set_format import SetFormat
    d = Document(empty).apply([SetFormat(rate=Fraction(30000, 1001)), Insert("v1", "a.mp4", TEN_SECONDS, id="A")], ids)
    assert d.project.rate == Fraction(30000, 1001) and d.project.track("v1").clip("A").length == 299
