"""Importing another ComfyShelf, the merge (notes/design/import.md, section 3): what was fetched moves into place and
the other database is merged into this one. It only adds, follows the answers to the questions, and run again adds
nothing twice."""
import json
import shutil
import time

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TMP
from app import db, export, prefs, users
from app.importing import look
from app.importing.merge import Merge
from app.states import IMG
from tests.samples import make_demo


@pytest.fixture(scope="module")
def theirs(tmp_path_factory):
    """The other install: a library of 29 images, scanned; its database copied and its file lists taken."""
    make_demo(TMP / "images")
    db._local.__dict__.clear()
    import app.web as web
    from app import context
    db.init(context.settings.db_path)
    prefs.forget()
    for k, v in (("library.scan.min_age", 0), ("library.scan.every_minutes", 0), ("gallery.scores.on", False)):
        prefs.put(k, v)
    with TestClient(web.app) as client:
        client.post("/api/jobs/scan")
        for _ in range(200):
            if not client.get("/api/jobs").json()["running"]:
                break
            time.sleep(0.05)
    folder = tmp_path_factory.mktemp("theirs")
    export.database_copy(folder / "theirs.sqlite")
    return folder, {k: export.files(k) for k in look.FILE_KINDS}, TMP / "images"


@pytest.fixture
def here(theirs, tmp_path, monkeypatch):
    """This install, new, with folders of its own; their files fetched into staging; their database opened."""
    folder, manifests, their_root = theirs
    from app import context
    roots = {k: tmp_path / k for k in ("images", "models", "uploads", "workflows", "templates")}
    for p in roots.values():
        p.mkdir()
    monkeypatch.setattr(export, "roots", lambda: roots)
    monkeypatch.setenv("ENGINE_CONFIG", str(tmp_path / "engine"))
    (tmp_path / "engine").mkdir()
    staged = tmp_path / "staged"
    for f in manifests["images"]:
        (staged / "images" / f["path"]).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(their_root / f["path"], staged / "images" / f["path"])
    shutil.copy(folder / "theirs.sqlite", tmp_path / "theirs.sqlite")
    db._local.__dict__.clear()
    db.init(tmp_path / "here.sqlite")
    src = look.open_source(tmp_path / "theirs.sqlite")
    yield {"src": src, "manifests": json.loads(json.dumps(manifests)), "staging": lambda k: staged / k, "roots": roots, "tmp": tmp_path}
    src.close()
    db._local.__dict__.clear()
    db.init(context.settings.db_path)


def merge(h, choices=None, answers=None, **state):
    s = {"choices": {k: True for k in look.KINDS} | (choices or {}),
         "questions": [{"id": k, "answer": v} for k, v in (answers or {}).items()], "address": "http://laptop:8865", **state}
    return Merge(s, h["src"], h["staging"], h["manifests"]).run()


def count(sql, *args):
    return db.connect().execute(sql, args).fetchone()[0]


def test_every_image_comes_with_what_was_read_from_it_into_root_s_space(here):
    done = merge(here)
    assert done["images"] == 29
    root_space = users.own_profile(db.connect(), users.root(db.connect()))["id"]
    rows = db.connect().execute("SELECT * FROM images").fetchall()
    assert len(rows) == 29 and {r["profile"] for r in rows} == {root_space} and all(r["missing"] == IMG.PRESENT for r in rows)
    assert all(r["path"].startswith(str(here["roots"]["images"] / ":root:") + "/") for r in rows)
    theirs = {r["sha256"]: r for r in here["src"].execute("SELECT * FROM images")}
    assert all(r["positive"] == theirs[r["sha256"]]["positive"] and r["made_at"] == theirs[r["sha256"]]["made_at"] for r in rows)
    assert count("SELECT COUNT(*) FROM prompts") == count("SELECT COUNT(DISTINCT prompt_hash) FROM images WHERE prompt_hash IS NOT NULL")


def test_merging_again_adds_nothing(here):
    merge(here)
    again = merge(here)
    assert again["images"] == 0 and count("SELECT COUNT(*) FROM images") == 29


def test_a_picture_already_here_in_another_space_is_copied_from_here(here):
    merge(here)
    c = db.connect()
    team = users.create_profile(c, "Team")
    here["src"].execute("INSERT INTO profiles (slug, name, owner, created_at) VALUES ('team', 'Team', NULL, 0)")
    one = here["manifests"]["images"][0]
    here["manifests"]["images"].append(one | {"space": "team", "path": "team/" + one["path"]})
    their_team = here["src"].execute("SELECT id FROM profiles WHERE slug = 'team'").fetchone()[0]
    row = dict(here["src"].execute("SELECT * FROM images WHERE sha256 = ?", (one["sha256"],)).fetchone())
    row.pop("id")
    row.update(profile=their_team, path="/elsewhere/team/x.png")
    here["src"].execute(f"INSERT INTO images ({','.join(row)}) VALUES ({','.join('?' * len(row))})", tuple(row.values()))
    assert merge(here)["images"] == 1
    got = c.execute("SELECT path FROM images WHERE profile = ?", (team["id"],)).fetchone()
    assert got and got["path"].startswith(str(here["roots"]["images"] / "team"))


def test_without_images_nothing_of_them_comes(here):
    done = merge(here, choices={"images": False})
    assert "images" not in done and count("SELECT COUNT(*) FROM images") == 0


def _ana(src, here_too=False):
    src.execute("INSERT INTO users (name, role, pw_hash, key, created_at) VALUES ('Ana', 'user', 'salt$hash', 'k', 1)")
    uid = src.execute("SELECT id FROM users WHERE name = 'Ana'").fetchone()[0]
    src.execute("INSERT INTO profiles (slug, name, owner, created_at) VALUES (':ana:', 'Ana', ?, 1)", (uid,))
    src.execute("UPDATE images SET profile = (SELECT id FROM profiles WHERE slug = ':ana:') WHERE id IN (SELECT id FROM images ORDER BY id LIMIT 3)")
    if here_too:
        users.create_user(db.connect(), "Ana")
    return uid


def _spaces_of_manifest(h):
    """The file lists, as the other install would list them after _ana: the space each image is in."""
    slugs = {r["sha256"]: r["slug"] for r in h["src"].execute("SELECT i.sha256, p.slug FROM images i JOIN profiles p ON p.id = i.profile")}
    for f in h["manifests"]["images"]:
        f["space"] = slugs[f["sha256"]]


def test_a_new_user_comes_with_their_password_and_their_images_into_their_space(here):
    _ana(here["src"])
    _spaces_of_manifest(here)
    merge(here)
    c = db.connect()
    ana = users.user_by_name(c, "Ana")
    assert ana and ana["pw_hash"] == "salt$hash"
    assert count("SELECT COUNT(*) FROM images WHERE profile = ?", users.own_profile(c, ana)["id"]) == 3


def test_a_user_on_both_sides_is_one_person_or_two_as_answered(here):
    _ana(here["src"], here_too=True)
    _spaces_of_manifest(here)
    merge(here, answers={"users": "different"})
    c = db.connect()
    assert users.user_by_name(c, "Ana (2)") and count("SELECT COUNT(*) FROM images WHERE profile = ?", users.own_profile(c, users.user_by_name(c, "Ana (2)"))["id"]) == 3
    assert count("SELECT COUNT(*) FROM images WHERE profile = ?", users.own_profile(c, users.user_by_name(c, "Ana"))["id"]) == 0


def test_without_users_every_image_goes_into_one_space(here):
    _ana(here["src"])
    _spaces_of_manifest(here)
    merge(here, choices={"users": False})
    c = db.connect()
    assert users.user_by_name(c, "Ana") is None and count("SELECT COUNT(DISTINCT profile) FROM images") == 1


def _stars(src_or_here, space, sha, stars, tag):
    src_or_here.execute("INSERT OR REPLACE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, 'stars', 'image', ?, ?, 0)", (space, sha, stars))
    src_or_here.execute("INSERT OR REPLACE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, 'tags', 'image', ?, ?, 0)", (space, sha, tag))


@pytest.mark.parametrize("answer, kept", [("ours", 5), ("theirs", 2)])
def test_one_value_that_differs_follows_the_answer_and_tags_are_combined(here, answer, kept):
    merge(here, choices={"details": False})
    c = db.connect()
    sha = here["manifests"]["images"][0]["sha256"]
    space = users.own_profile(c, users.root(c))["id"]
    _stars(c, space, sha, 5, "cafe")
    c.commit()
    _stars(here["src"], 0, sha, 2, "street")
    merge(here, answers={"details": answer})
    values = lambda attr: sorted(r[0] for r in c.execute("SELECT value FROM attribute_values WHERE attr = ? AND target = ?", (attr, sha)))  # noqa: E731
    assert values("stars") == [kept] and values("tags") == ["cafe", "street"]


def test_an_attribute_defined_differently_is_kept_or_comes_as_a_second_one(here):
    c = db.connect()
    c.execute("INSERT INTO attribute_defs (id, def, at) VALUES ('style', ?, 0)", (json.dumps({"label": "Style", "type": "choice", "options": {"choices": ["a"]}}),))
    c.commit()
    here["src"].execute("INSERT INTO attribute_defs (id, def, at) VALUES ('style', ?, 0)", (json.dumps({"label": "Style", "type": "number", "options": {}}),))
    here["src"].execute("INSERT INTO attribute_defs (id, def, at) VALUES ('mood', ?, 0)", (json.dumps({"label": "Mood", "type": "text", "options": {}}),))
    merge(here, answers={"attributes": "theirs"})
    defs = {r[0]: json.loads(r[1]) for r in c.execute("SELECT id, def FROM attribute_defs")}
    assert defs["style"]["type"] == "choice" and defs["style_2"] == {"label": "Style (2)", "type": "number", "options": {}} and "mood" in defs


@pytest.mark.parametrize("answer, files", [("both", {"m.safetensors": b"ours", "m-imported.safetensors": b"theirs", "new.safetensors": b"new"}),
                                           ("skip", {"m.safetensors": b"ours", "new.safetensors": b"new"})])
def test_a_model_with_the_same_name_and_other_content_is_kept_beside_or_skipped(here, answer, files):
    models = here["roots"]["models"]
    (models / "m.safetensors").write_bytes(b"ours")
    staged = here["staging"]("models")
    staged.mkdir(parents=True)
    (staged / "m.safetensors").write_bytes(b"theirs")
    (staged / "new.safetensors").write_bytes(b"new")
    here["manifests"]["models"] = [{"path": "m.safetensors", "size": 6}, {"path": "new.safetensors", "size": 3}]
    merge(here, answers={"models": answer})
    assert {p.name: p.read_bytes() for p in models.iterdir()} == files


@pytest.mark.parametrize("answer, commit", [("ours", "aaa"), ("theirs", "bbb")])
def test_node_packs_are_added_to_the_list_and_a_version_follows_the_answer(here, answer, commit):
    from app import manager
    manager.write_packs([], [manager.Pack("https://github.com/a/one", "aaa")])
    merge(here, answers={"packs": answer}, packs=[{"url": "https://github.com/a/one", "commit": "bbb"}, {"url": "https://github.com/b/two", "commit": "ccc"}])
    got = {p.url: p.commit for p in manager.read_packs()[1]}
    assert got == {"https://github.com/a/one": commit, "https://github.com/b/two": "ccc"}


def test_waiting_jobs_join_the_end_of_the_queue_in_their_order(here):
    from app.states import JOB
    for i, state in enumerate((JOB.WAITING, JOB.DONE, JOB.WAITING)):
        here["src"].execute("INSERT INTO queue (id, position, state, graph, profile) VALUES (?, ?, ?, '{}', 0)", (f"j{i}", i, state))
    c = db.connect()
    c.execute("INSERT INTO queue (id, position, state, graph, profile) VALUES ('mine', 10, ?, '{}', 0)", (JOB.WAITING,))
    c.commit()
    merge(here, choices={"images": False})
    assert [r[0] for r in c.execute("SELECT id FROM queue ORDER BY position")] == ["mine", "j0", "j2"]
    assert {r[0] for r in c.execute("SELECT source FROM queue WHERE id LIKE 'j%'")} == {"import"}


def test_a_trashed_image_comes_into_the_trash(here):
    one = here["manifests"]["images"].pop(0)
    here["src"].execute("UPDATE images SET missing = ?, trashed = 123 WHERE sha256 = ?", (IMG.TRASHED, one["sha256"]))
    (here["staging"]("trash") / ".trash/b").mkdir(parents=True)
    shutil.move(here["staging"]("images") / one["path"], here["staging"]("trash") / ".trash/b/x.png")
    here["manifests"]["trash"] = [one | {"path": ".trash/b/x.png"}]
    merge(here)
    r = db.connect().execute("SELECT * FROM images WHERE sha256 = ?", (one["sha256"],)).fetchone()
    assert r["missing"] == IMG.TRASHED and r["trashed"] == 123 and "/.trash/import-" in r["path"] and r["origin"]


def test_artifacts_and_the_prompt_helper_s_corrections_come_with_their_images(here):
    """An image's job and its artifacts (a step, and the original Enhance replaced), each file into .artifacts/ as it
    was there; the prompt helper's finished rewrites in the space they map to. Run again: nothing twice."""
    src, staged = here["src"], here["staging"]("artifacts")
    sha, job = src.execute("SELECT sha256 FROM images WHERE missing = 0 ORDER BY id LIMIT 1").fetchone()[0], "6f1c2b9e-0000-4000-8000-000000000001"
    src.execute("UPDATE images SET job = ? WHERE sha256 = ?", (job, sha))
    entries = []
    for i, (kind, label, body) in enumerate((("original", "Original", b"original picture"), ("step", "Before hires pass", b"step picture"))):
        rel = f".artifacts/{job}/{kind}.png"
        (staged / rel).parent.mkdir(parents=True, exist_ok=True)
        (staged / rel).write_bytes(body)
        h = __import__("hashlib").sha256(body).hexdigest()
        cur = src.execute("INSERT INTO artifacts (job, kind, label, ord, path, sha256, profile) VALUES (?, ?, ?, ?, ?, ?, 1)",
                          (job, kind, label, i, f"/their/output/{rel}", h))
        entries.append({"path": rel, "size": len(body), "sha256": h, "id": cur.lastrowid, "job": job})
    src.execute("INSERT INTO prompt_rewrites (profile, style, source, state, result, final, at) VALUES (1, 'natural', 'un gato', 'done', 'a cat', 'a black cat', 1)")
    src.execute("INSERT INTO prompt_rewrites (profile, style, source, state) VALUES (1, 'natural', 'waiting one', 'waiting')")
    src.commit()
    here["manifests"]["artifacts"] = entries
    done = merge(here)
    assert done["artifacts"] == 2 and done["rewrites"] == 1
    assert count("SELECT COUNT(*) FROM images WHERE job = ?", job) == 1  # the image keeps its job: what links it to them
    rows = db.connect().execute("SELECT kind, path FROM artifacts WHERE job = ? ORDER BY ord", (job,)).fetchall()
    assert [r["kind"] for r in rows] == ["original", "step"]
    for r in rows:
        p = __import__("pathlib").Path(r["path"])
        assert p.is_file() and p.is_relative_to(here["roots"]["images"] / ".artifacts" / job)
    assert db.connect().execute("SELECT final FROM prompt_rewrites").fetchall()[0][0] == "a black cat"
    again = merge(here)
    assert again["artifacts"] == 0 and again["rewrites"] == 0 and count("SELECT COUNT(*) FROM artifacts") == 2
