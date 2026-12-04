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
