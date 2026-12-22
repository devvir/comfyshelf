"""The settings: drawn from their models, checked by their types, kept across renames."""
import json

import pytest

from app import db, prefs


@pytest.fixture
def fresh(tmp_path):
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    prefs.forget()
    yield db.connect()
    prefs.forget()


def test_listing_is_whole(fresh):
    items = prefs.listing()
    keys = {p["key"] for p in items}
    assert len(keys) == len(items) == len(prefs.FIELDS)
    for p in items:
        assert p["group"] and p["icon"] and p["label"] and p["kind"]
        assert not p["needs"] or p["needs"] in keys, p["key"]  # a setting it needs exists
        if p["kind"] != "preset":
            assert prefs.check(p["key"], p["default"]) == p["default"], p["key"]  # every default passes its own check


def test_presets_are_valid_and_shown(fresh):
    for name, sets in prefs.PRESETS["auto.when.preset"].items():
        for k, v in sets.items():
            assert prefs.check(k, v) == v, (name, k)
        prefs.put("auto.when.preset", name)
        assert prefs.preset_in_use("auto.when.preset") == name


def test_typed_and_by_path(fresh):
    prefs.put("auto.quality.min_stars", 4)
    assert prefs.now().auto.quality.min_stars == prefs.get("auto.quality.min_stars") == 4
    assert prefs.now().enhance.textures.scale == 1.5
    with pytest.raises(prefs.PrefError, match="0 to 5"):
        prefs.put("auto.quality.min_stars", 9)
    with pytest.raises(prefs.PrefError, match="whole number"):
        prefs.put("auto.quality.min_stars", 2.5)
    with pytest.raises(prefs.PrefError, match="one of Off"):
        prefs.put("auto.when.mode", "maybe")


def test_settings_named_before_keep_their_values(tmp_path):
    """A database whose settings have the old flat names: they keep their values under the new ones."""
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    c = db.connect()
    c.execute("PRAGMA user_version = 1")
    for k, v in (("enhance_cfg", 1.0), ("enhance_scheduler", "exponential"), ("auto_mode", "dry")):
        c.execute("INSERT INTO settings(key, value) VALUES (?, ?)", ("pref:" + k, json.dumps(v)))
    c.commit()
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    prefs.forget()
    s = prefs.now()
    assert (s.enhance.sampling.cfg, s.enhance.sampling.scheduler, s.auto.when.mode) == (1.0, "exponential", "dry")
    prefs.forget()


def test_every_setting_says_what_it_does_on_its_label():
    """A label cannot say it all: every setting has a tip of a sentence or two (shown on hovering, focusing or
    tapping its label), written as the app talking to its user."""
    from app import inspection
    tips = {k: f[3].json_schema_extra.get("tip", "") for k, f in prefs.FIELDS.items()}
    assert not [k for k, t in tips.items() if not t], "settings without a tip"
    for k, t in tips.items():
        assert t[0].isupper() and t.endswith(".") and len(t) <= 260, (k, t)
    for c in inspection.ALL:  # Inspect's options too
        assert all(o.tip for o in c.options), c.id
