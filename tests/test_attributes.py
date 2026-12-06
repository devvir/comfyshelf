"""The attributes registry (app/attributes): every definition valid, and today's filters described exactly, so the
code that reads the registry (query, facets, the sidebar) can take over from the code that lists them by hand."""
from __future__ import annotations

import pytest

from app import attributes as A  # app.query and app.facets are imported in the tests: importing them reads the settings (test_web sets them first)


def test_every_definition_is_valid():
    A.load()
    assert {m.id for m in A.all_modules()} >= {"core_generation", "core_labels", "core_stars", "core_status"}
    assert all(m.builtin for m in A.all_modules() if m.id.startswith("core_"))
    assert [a.id for a in A.all() if a.role == "folder"] == ["collection"]


def test_the_sidebar_is_described_as_it_is():
    from app import facets, query
    keys = [a.key for a in A.in_sidebar()]
    assert keys == ["coll", "tag", "stars", "auto", "model", "lora", "sampler", "scheduler", "steps", "cfg", "seed", "made", "meta"]
    # the values the sidebar lists, as before the registry
    assert facets.keys() == ["prompt", "model", "lora", "sampler", "scheduler", "steps", "cfg", "seed", "coll", "tag", "stars", "auto"]
    # the address: every filter's list and extra value, as before
    import inspect
    assert set(inspect.signature(query.image_filter).parameters) == {"prompt", "model", "lora", "sampler", "scheduler", "steps", "cfg", "seed", "coll", "tag",
                                                                     "stars", "auto", "seeds", "starsby", "tagmode", "made", "meta", "q", "missing", "focus"}


def test_axes_are_described_as_they_are():
    assert [a.id for a in A.all() if a.show.axis] == ["prompt", "model", "lora", "lora_strength", "sampler", "scheduler", "steps", "cfg", "seed", "dims"]


def test_a_bad_definition_says_what_is_wrong():
    bad = A.Attribute("age", "Age", "choice", "user", module="mine")
    with pytest.raises(A.DefinitionError, match="needs choices"):
        A._check(bad, A.all_types())
    with pytest.raises(A.DefinitionError, match="no type"):
        A._check(A.Attribute("x", "X", "nope", "user"), A.all_types())
    with pytest.raises(A.DefinitionError, match="min is above max"):
        A._check(A.Attribute("x", "X", "rating", "user", options={"min": 5, "max": 1}), A.all_types())
