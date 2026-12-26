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
    assert keys == ["kind", "coll", "tag", "stars", "checked", "flaws", "auto", "enhanced", "model", "lora", "sampler", "scheduler", "steps", "cfg", "seed", "made", "meta"]
    assert facets.keys() == ["prompt", "model", "lora", "lora_strength", "sampler", "scheduler", "steps", "cfg", "seed", "dims", "checked", "flaws", "coll", "tag", "name", "enhanced", "stars", "auto"]
    # the address: every filter's list and extra value, as before
    import inspect
    assert set(inspect.signature(query.image_filter).parameters) == {"prompt", "model", "lora", "sampler", "scheduler", "steps", "cfg", "seed", "coll", "tag", "name",
                                                                     "stars", "auto", "enhanced", "seeds", "lstr", "lora_strength", "dims", "starsby", "tagmode", "made", "meta", "q", "missing", "focus", "request",
                                                                     "checked", "flaws", "flaws_mode", "kept", "queued", "trashed", "kind", "lora_mode", "like", "likeby", "likecut"}


def test_axes_are_described_as_they_are():
    assert [a.id for a in A.all() if a.show.axis] == ["prompt", "model", "lora", "lora_strength", "sampler", "scheduler", "steps", "cfg", "seed", "dims", "checked", "flaws", "enhanced"]


def test_a_bad_definition_says_what_is_wrong():
    bad = A.Attribute("age", "Age", "choice", "user", module="mine")
    with pytest.raises(A.DefinitionError, match="needs choices"):
        A._check(bad, A.all_types())
    with pytest.raises(A.DefinitionError, match="no type"):
        A._check(A.Attribute("x", "X", "nope", "user"), A.all_types())
    with pytest.raises(A.DefinitionError, match="min is above max"):
        A._check(A.Attribute("x", "X", "rating", "user", options={"min": 5, "max": 1}), A.all_types())


def test_tags_move_to_attribute_values(tmp_path):
    """Migration 10: a prompt's tags and an image's own (an own empty list too) become attribute values, in order."""
    import sqlite3

    from app import db, migrations
    from app.attributes import storage
    c = sqlite3.connect(tmp_path / "old.sqlite")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    c.execute("ALTER TABLE submissions ADD COLUMN labels TEXT")  # as a database of that version had it
    c.execute("DROP TABLE attribute_values")
    c.execute("INSERT INTO prompts (profile, hash, tags) VALUES (0, 'p1', '[\"sunny\", \"Park\"]'), (2, 'p2', '[]')")
    c.execute("INSERT INTO image_labels (profile, sha256, collection, tags) VALUES (0, 's1', NULL, '[\"mine\"]'), (0, 's2', 'here', '[]'), (0, 's3', NULL, NULL)")
    c.execute("PRAGMA user_version = 9")
    c.commit()
    db.migrate(c)
    assert storage.prompt_values(c, "tags", 0, "p1") == ["sunny", "Park"] and storage.prompt_values(c, "tags", 2, "p2") == []
    assert storage.image_values(c, "tags", 0, "s1") == ["mine"] and storage.image_values(c, "tags", 0, "s2") == [] and storage.image_values(c, "tags", 0, "s3") is None
    assert [tuple(r) for r in c.execute("SELECT sha256, collection FROM image_labels ORDER BY sha256")] == [("s1", None), ("s2", "here"), ("s3", None)]  # as they were
    assert c.execute("SELECT tags FROM prompts WHERE hash = 'p1'").fetchone()[0] == '["sunny", "Park"]'  # kept for an earlier version
    assert c.execute("PRAGMA user_version").fetchone()[0] == len(migrations.steps())


def test_stars_move_to_each_space_with_the_image(tmp_path):
    """Migration 11: a rating goes to every space that has an image with that content (root's when none has)."""
    import sqlite3

    from app import db
    from app.attributes import storage
    c = sqlite3.connect(tmp_path / "old.sqlite")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    c.execute("ALTER TABLE submissions ADD COLUMN labels TEXT")  # as a database of that version had it
    for i, (sha, profile) in enumerate((("a", 0), ("a", 3), ("b", 3))):
        c.execute("INSERT INTO images (sha256, size, mtime_ns, path, profile) VALUES (?, 0, 0, ?, ?)", (sha, f"/{i}.png", profile))
    c.execute("INSERT INTO ratings (sha256, stars, at) VALUES ('a', 4, 1), ('b', 2, 1), ('gone', 5, 1)")
    c.execute("PRAGMA user_version = 10")
    c.commit()
    db.migrate(c)
    stars = lambda p, s: storage.image_values(c, "stars", p, s)
    assert (stars(0, "a"), stars(3, "a"), stars(3, "b"), stars(0, "b"), stars(0, "gone")) == ([4], [4], [2], None, [5])


def test_collections_move_to_attribute_values(tmp_path):
    """Migration 13: a prompt's collection (its name) and an image's own become attribute values, in each space;
    every image keeps the collection it had, and the old columns stay as they were."""
    import sqlite3

    from app import db, migrations, labels
    c = sqlite3.connect(tmp_path / "old.sqlite")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    c.execute("ALTER TABLE submissions ADD COLUMN labels TEXT")  # as a database of that version had it
    c.execute("INSERT INTO prompts (profile, hash, alias) VALUES (0, 'p1', 'outdoors/park'), (3, 'p1', 'mine'), (0, 'p2', ''), (0, 'p3', NULL)")
    c.execute("INSERT INTO image_labels (profile, sha256, collection) VALUES (0, 'a', 'kept apart'), (0, 'b', NULL), (3, 'c', 'default')")
    shots = [("a", 0, "p1"), ("b", 0, "p1"), ("c", 3, "p1"), ("d", 3, "p1"), ("e", 0, "p2"), ("f", 0, "p3"), ("g", 0, None)]
    for i, (sha, profile, h) in enumerate(shots):
        c.execute("INSERT INTO images (sha256, size, mtime_ns, path, profile, prompt_hash) VALUES (?, 0, 0, ?, ?, ?)", (sha, f"/{i}.png", profile, h))
    before = {r[0]: r[1] for r in c.execute("""SELECT i.sha256, COALESCE(l.collection, p.alias, 'default') FROM images i
                                                LEFT JOIN image_labels l ON l.profile = i.profile AND l.sha256 = i.sha256
                                                LEFT JOIN prompts p ON p.profile = i.profile AND p.hash = i.prompt_hash""")}
    before = {k: (v or "default") for k, v in before.items()}  # an empty name was no name
    c.execute("PRAGMA user_version = 12")
    c.commit()
    db.migrate(c)
    after = {r[0]: r[1] for r in c.execute(f"SELECT sha256, {labels.EFF_COLL} FROM images")}
    assert after == before == {"a": "kept apart", "b": "outdoors/park", "c": "default", "d": "mine", "e": "default", "f": "default", "g": "default"}
    assert labels.prompt_names(c, 0) == {"p1": "outdoors/park"} and labels.prompt_names(c, 3) == {"p1": "mine"}
    assert c.execute("SELECT alias FROM prompts WHERE profile = 0 AND hash = 'p1'").fetchone()[0] == "outdoors/park"  # kept for an earlier version
    assert c.execute("SELECT collection FROM image_labels WHERE sha256 = 'a'").fetchone()[0] == "kept apart"
    assert c.execute("PRAGMA user_version").fetchone()[0] == len(migrations.steps())


def test_a_page_of_another_site_cannot_make_changes():
    """While root has no password every request is root's: a page of another site must not be able to act here."""
    from app.access import from_elsewhere
    assert from_elsewhere("POST", {"sec-fetch-site": "cross-site"}) and from_elsewhere("POST", {"sec-fetch-site": "same-site"})
    assert not from_elsewhere("POST", {"sec-fetch-site": "same-origin"}) and not from_elsewhere("GET", {"sec-fetch-site": "cross-site"})
    assert from_elsewhere("POST", {"origin": "https://evil.example", "host": "localhost:8865"})
    assert not from_elsewhere("POST", {"origin": "http://localhost:8865", "host": "localhost:8865"})
    assert not from_elsewhere("DELETE", {})  # no browser: the command line, the tests
    assert from_elsewhere("PUT", {"origin": "null"})
    # plain http to another device's address: no Sec-Fetch-Site; the page's own address and port, as the proxy passes it
    phone = {"origin": "http://192.168.0.108:8865", "host": "127.0.0.1:8864", "x-forwarded-host": "192.168.0.108:8865"}
    assert not from_elsewhere("PUT", phone)
    assert from_elsewhere("PUT", {**phone, "origin": "http://192.168.0.108:8188"})  # another port: another site (ComfyUI's page)


def test_attributes_of_ones_own_already_there_when_the_app_starts(tmp_path):
    """A fresh start with attributes root defined earlier (and a module switched off): they load, once."""
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    first = f"""
from pathlib import Path
from app import db
from app.attributes import defined
db.init(Path({str(tmp_path / 'shelf.sqlite')!r}))
c = db.connect()
defined.define(c, "Style", "choice", options={{"choices": ["photo", "painting"]}})
c.execute("INSERT INTO attribute_modules (id, enabled) VALUES ('core_stars', 0)")
c.commit()
"""
    then = f"""
from pathlib import Path
from app import attributes, db
db.init(Path({str(tmp_path / 'shelf.sqlite')!r}))
ids = {{a.id for a in attributes.all()}}
assert "style" in ids and "stars" not in ids, ids
print("ok")
"""
    for code in (first, then):
        r = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.strip() == "ok"


def test_an_installed_modules_code_runs_once_and_its_own_types_are_known_to_it(tmp_path):
    """An extension's code asks for the types while they are being read. It ran again and again until Python gave up,
    its listeners were added at every settings change, and a number type of its own had no ranges."""
    import subprocess
    import sys
    from pathlib import Path
    d = tmp_path / "data" / "modules" / "heat"
    d.mkdir(parents=True)
    (d / "manifest.json").write_text('{"id": "heat", "label": "Heat"}')
    (d / "server.py").write_text("""
import builtins
from app import events
from app.attributes import Module, Type, all_types
from app.attributes.kit import attribute
builtins.RUNS = getattr(builtins, "RUNS", 0) + 1
TYPES = [Type("degrees", "Degrees", "number", match="number", ranged=True)] if WITH_TYPE else []
MODULE = Module("heat", "Heat", attributes=(attribute("heat", "Heat", "degrees" if WITH_TYPE else "number"),))
@events.on("image.arrived")
def heard(e): pass
""")
    code = """
import builtins, os, sys
builtins.WITH_TYPE = sys.argv[1] == "1"
from app import attributes, context, events
from app import db
db.init(context.settings.data_dir / "x.sqlite")
attributes.reload()
assert builtins.RUNS == 1 + builtins.WITH_TYPE, builtins.RUNS
attributes.reload()  # a setting changed: the code there is goes on
assert builtins.RUNS == 1 + builtins.WITH_TYPE, builtins.RUNS
assert "heat_ranges" in [p.name for p in attributes.get("heat").hooks.params], attributes.get("heat").hooks.params
assert len([f for f in events._listeners["image.arrived"] if f.__name__ == "heard"]) == 1
print("ok")
"""
    import os
    for own in "01":
        env = {**os.environ, "APP_DATA_DIR": str(tmp_path / "data"), "SCAN_DIRS": str(tmp_path / "images")}
        r = subprocess.run([sys.executable, "-c", code, own], cwd=Path(__file__).resolve().parent.parent, env=env, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0 and r.stdout.strip() == "ok" and "Recursion" not in r.stderr, r.stderr[-2000:]


def test_a_module_link_is_https_wherever_it_leads():
    """The download follows a redirect to https only, and refuses a link that is not https before asking."""
    import urllib.error
    import urllib.request

    import pytest

    from app.extensions import installing as installed
    with pytest.raises(ValueError):
        installed.download("http://example.test/m.zip")
    h = installed._HttpsOnly()
    req = urllib.request.Request("https://example.test/m.zip")
    with pytest.raises(urllib.error.URLError):
        h.redirect_request(req, None, 302, "Found", {}, "http://127.0.0.1:8188/m.zip")
    with pytest.raises(urllib.error.URLError):
        h.redirect_request(req, None, 302, "Found", {}, "file:///etc/passwd")
    assert h.redirect_request(req, None, 302, "Found", {}, "https://cdn.example.test/m.zip").full_url == "https://cdn.example.test/m.zip"


def test_a_waiting_job_s_own_values_move_to_its_queued_row(tmp_path):
    """Migration 30: what a submission kept for a waiting job (stars, tags saying what was done) becomes the own
    values of the job's queued row; what is a prompt's is left behind; the column goes."""
    import sqlite3

    from app import db
    c = sqlite3.connect(tmp_path / "old.sqlite")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    c.execute("ALTER TABLE submissions ADD COLUMN labels TEXT")
    c.execute("INSERT INTO queue (id, position, state, graph, created_at, profile) VALUES ('w', 1, 'waiting', '{}', 1, 2), ('d', 2, 'done', '{}', 1, 2)")
    for pid, given in (("w", '{"stars": 4, "collection": "old", "tags": ["x", "enhanced-face"]}'), ("d", '{"stars": 1}')):
        c.execute("INSERT INTO submissions (prompt_id, gen_sig, created, kind, labels, profile) VALUES (?, 's', 1, 'task', ?, 2)", (pid, given))
    c.execute("PRAGMA user_version = 29")
    c.commit()
    db.migrate(c)
    got = [tuple(r) for r in c.execute("SELECT profile, attr, target, value FROM attribute_values WHERE kind = 'image' ORDER BY attr, rowid")]
    assert got == [(2, "enhanced", "job-w", "face"), (2, "stars", "job-w", 4), (2, "tags", "job-w", "x")]  # migration 31 ran too
    assert "labels" not in {r[1] for r in c.execute("PRAGMA table_info(submissions)")}


def test_enhanced_tags_become_the_enhanced_attribute(tmp_path):
    """Migration 31: an image's enhanced-... tag is its Enhanced value; own tags kept only to hold it are dropped,
    a real override stays."""
    import sqlite3

    from app import db
    from app.attributes import storage
    c = sqlite3.connect(tmp_path / "old.sqlite")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path, prompt_hash, profile) VALUES ('s1', 1, 1, 'a', 'p', 2), ('s2', 1, 1, 'b', 'p', 2), ('s3', 1, 1, 'c', 'p', 2)")
    storage.put(c, "tags", 2, "prompt", ["p"], ["Sunny", "park"])
    storage.put(c, "tags", 2, "image", ["s1"], ["sunny", "park", "enhanced-face-upscaled"])  # its prompt's, and what was done
    storage.put(c, "tags", 2, "image", ["s2"], ["mine", "enhanced-people"])                  # an override of its own
    storage.put(c, "tags", 2, "image", ["s3"], ["other"])                                    # not enhanced: untouched
    c.execute("PRAGMA user_version = 30")
    c.commit()
    db.migrate(c)
    assert storage.image_values(c, "enhanced", 2, "s1") == ["face-upscaled"] and storage.image_values(c, "tags", 2, "s1") is None
    assert storage.image_values(c, "enhanced", 2, "s2") == ["people"] and storage.image_values(c, "tags", 2, "s2") == ["mine"]
    assert storage.image_values(c, "enhanced", 2, "s3") is None and storage.image_values(c, "tags", 2, "s3") == ["other"]


def test_a_filter_about_images_is_left_out_while_videos_are_listed_and_kept_picked():
    """Checked and Flaws are about pictures (Inspect checks no videos): picked while Videos is listed, they narrow
    nothing; with Images or All listed, they apply as picked."""
    from app.attributes.filtering import Filter
    flaws = A.by_key("flaws")
    assert flaws.kinds == ("images",) and A.applies(flaws, "images") and A.applies(flaws, "all") and not A.applies(flaws, "videos")
    assert not A.by_key("stars").kinds  # about every kind
    picked = {"flaws": ["hands"], "checked": ["flagged"]}
    sql = lambda kind: Filter(dict(picked), {"kind": kind}).where()[0]  # noqa: E731
    assert sql("videos") == Filter({}, {"kind": "videos"}).where()[0]
    assert sql("images") != Filter({}, {"kind": "images"}).where()[0] and sql("all") != Filter({}, {"kind": "all"}).where()[0]
    assert Filter({}, {}).kind == "images"


def test_a_filter_offers_the_images_without_a_value_and_those_with_any(tmp_path):
    """Not enhanced: counted among the files listed, and what is picked is what was counted. The same for tags (an
    image's own "none" counts as none, its prompt's as its own) and for automatic enhancement's decisions."""
    from app import counts, db, facets
    from app.attributes import storage
    from app.attributes.filtering import Filter
    db._local.__dict__.clear()
    db.init(tmp_path / "n.sqlite")
    counts._kept.clear()
    c = db.connect()
    for sha, prompt, path, meta in (("a", "p1", "a.png", 1), ("b", "p1", "b.png", 1), ("c", "p2", "c.png", 1), ("d", "p2", "d.mp4", 1), ("e", None, "e.png", 0)):
        c.execute("INSERT INTO images (sha256, size, mtime_ns, path, made_at, has_meta, prompt_hash, profile, kind) VALUES (?, 0, 0, ?, 1, ?, ?, 0, ?)", (sha, path, meta, prompt, "videos" if path.endswith("mp4") else "images"))
    c.commit()
    offered = lambda key, extra=None, picked=None: {o["value"]: o["count"] for o in facets.sidebar(c, Filter(picked or {}, {"meta": "with", **(extra or {})}))["values"][key]["items"]}  # noqa: E731

    def shown(key, vals, extra=None):
        w, a = Filter({key: vals}, {"meta": "with", **(extra or {})}).where()
        return "".join(r[0] for r in c.execute(f"SELECT sha256 FROM images WHERE {w} ORDER BY sha256", a))
    assert offered("enhanced") == {}  # nothing enhanced yet: nothing to tell apart
    storage.put(c, "enhanced", 0, "image", ["a"], ["face"])
    c.commit()
    assert list(offered("enhanced").items()) == [("(none)", 2), ("(any)", 1), ("face", 1)]  # b and c: the video is not listed, e has no metadata
    assert [o["label"] for o in facets.sidebar(c, Filter({}, {}))["values"]["enhanced"]["items"][:2]] == ["not enhanced", "enhanced, any way"]
    assert (shown("enhanced", ["(none)"]), shown("enhanced", ["(any)"]), shown("enhanced", ["(none)", "face"])) == ("bc", "a", "abc")
    assert offered("enhanced", {"kind": "all", "meta": ""})["(none)"] == 4 == len(shown("enhanced", ["(none)"], {"kind": "all", "meta": ""}))
    assert facets.all_values(c, "enhanced") == [{"value": "face", "count": 1, "label": None}]  # not a value to give an image
    storage.put(c, "tags", 0, "prompt", ["p1"], ["sunny"])
    storage.put(c, "tags", 0, "image", ["b"], [])  # its own "none", over its prompt's
    c.execute("INSERT INTO auto (image_id, state) SELECT id, 'passed' FROM images WHERE sha256 = 'a'")
    c.commit()
    assert offered("tag") == {"(none)": 2, "sunny": 1} and shown("tag", ["(none)"]) == "bc"
    assert shown("tag", ["(none)", "sunny"], {"tagmode": "all"}) == ""  # both at once: no image
    assert offered("auto")["(none)"] == 2 and shown("auto", ["(none)"]) == "bc"
    db.release()
