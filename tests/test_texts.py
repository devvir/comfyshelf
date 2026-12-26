"""What ComfyShelf tells a model, read and changed by its user (app/texts)."""
from __future__ import annotations

import pytest

from app import db, prompting, texts

from .test_prompting import app  # noqa: F401 - the app with an engine


def _set(c, id):
    return next(s for s in c.get("/api/texts").json() if s["id"] == id)


def _entry(c, id, entry):
    return next(e for e in _set(c, id)["entries"] if e["id"] == entry)


def test_a_text_is_changed_followed_and_put_back(app):  # noqa: F811
    c, _ = app
    first = _entry(c, "prompting.styles", "natural")
    assert first["values"]["instructions"] == first["first"]["instructions"] and not first["changed"] and not first["own"]
    assert c.put("/api/texts/prompting.styles/natural", json={"values": {"instructions": "Say it in one sentence.", "unknown": "x"}}).status_code == 200
    now = _entry(c, "prompting.styles", "natural")
    assert now["changed"] and now["values"]["instructions"] == "Say it in one sentence." and now["first"] == first["first"]
    r = c.post("/api/prompting/rewrite", json={"text": "un zorro", "family": "zimage"}).json()
    assert r["told"].startswith("Say it in one sentence.")  # and what was told is kept with what was written
    # typed back as it was: nothing of it is a change any more, so it follows ComfyShelf's again
    c.put("/api/texts/prompting.styles/natural", json={"values": first["values"]})
    assert not _entry(c, "prompting.styles", "natural")["changed"] and db.connect().execute("SELECT count(*) FROM texts").fetchone()[0] == 0
    c.put("/api/texts/prompting.styles/natural", json={"values": {"instructions": "Other."}})
    c.delete("/api/texts/prompting.styles/natural")
    assert _entry(c, "prompting.styles", "natural")["values"] == first["values"]


def test_a_style_of_ones_own_is_added_used_and_removed(app):  # noqa: F811
    c, _ = app
    id = c.post("/api/texts/prompting.styles", json={"label": "Anime words", "values": {"instructions": "Write booru tags.", "families": "illustrious"}}).json()["id"]
    assert _entry(c, "prompting.styles", id)["own"] and prompting.style_for("illustrious").id == id
    assert c.post("/api/prompting/rewrite", json={"text": "x", "family": "illustrious"}).json()["told"].startswith("Write booru tags.")
    assert c.post("/api/texts/prompting.styles", json={"label": " ", "values": {}}).status_code == 422
    assert c.post("/api/texts/prompting.tasks", json={"label": "x", "values": {}}).status_code == 422  # nothing to add there
    c.delete(f"/api/texts/prompting.styles/{id}")
    assert prompting.style_for("illustrious").id == "natural" and c.put(f"/api/texts/prompting.styles/{id}", json={"values": {}}).status_code == 422


def test_what_is_always_added_is_shown(app):  # noqa: F811
    assert _set(app[0], "prompting.styles")["always"] == prompting.CLEAN


@pytest.mark.parametrize("text, holes, out", [
    ("Rules:\n- {a}\n- {b}\nPace: {a}\nEnd {a} {b}.", {"a": "", "b": "two"}, "Rules:\n- two\nEnd two."),
    ('Answer {"x": {n}} and {who}', {"n": 3}, 'Answer {"x": 3} and {who}'),
    ("One\n\n{a}\n\nTwo", {"a": ""}, "One\n\nTwo"),
    ("{a}", {"a": "says {b}", "b": "no"}, "says {b}"),
])
def test_the_holes_of_a_text(text, holes, out):
    assert texts.fill(text, holes) == out


def test_every_text_says_what_goes_in_its_holes(app):  # noqa: F811
    """A name in braces in one of ComfyShelf's texts is one it fills, and each it says it fills is in the text."""
    import re
    for t in texts.sets().values():
        for e in t.entries():
            named = {m for v in e.values.values() for m in re.findall(r"\{(\w+)\}", v)}
            assert named == set(e.holes), (t.id, e.id, named ^ set(e.holes))
            assert set(e.values) == {f.id for f in t.fields}, (t.id, e.id)
        assert t.label and t.group and all(f.label for f in t.fields)
