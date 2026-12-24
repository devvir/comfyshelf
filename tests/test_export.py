"""Another ComfyShelf reads this one through /api/export (notes/design/import.md): a summary, the files of each kind,
one file at a time, and a copy of the database. Nothing outside a kind's folder can be read."""
import shutil
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TMP
from app import db, export, prefs
from tests.samples import make_demo


@pytest.fixture(scope="module")
def c():
    make_demo(TMP / "images")
    db._local.__dict__.clear()
    import app.web as web
    from app import context
    db.init(context.settings.db_path)
    prefs.forget()
    prefs.put("library.scan.min_age", 0)
    prefs.put("gallery.scores.on", False)
    with TestClient(web.app) as client:
        client.post("/api/jobs/scan")
        for _ in range(200):
            if not client.get("/api/jobs").json()["running"]:
                break
            time.sleep(0.05)
        yield client


def test_the_summary_counts_what_an_import_would_bring(c):
    from app.migrations import steps
    s = c.get("/api/export/summary").json()
    assert s["version"] == len(steps()) and s["kinds"]["images"]["n"] == 29 and s["kinds"]["images"]["bytes"] > 0
    assert s["kinds"]["trash"]["n"] == 0 and {"root"} <= {u["name"] for u in s["users"]}


def test_the_images_are_listed_by_content_and_space_and_read_one_at_a_time(c):
    fs = c.get("/api/export/files", params={"kind": "images"}).json()["files"]
    assert len(fs) == 29 and all(f["sha256"] and not f["path"].startswith("/") for f in fs)
    one = fs[0]
    got = c.get("/api/export/file", params={"kind": "images", "path": one["path"]})
    assert got.status_code == 200 and len(got.content) == one["size"]


@pytest.mark.parametrize("path", ["../data/comfyshelf.sqlite", "/etc/passwd", ".staging/x.png", "", "a//b.png"])
def test_nothing_outside_a_kinds_folder_can_be_read(c, path):
    assert c.get("/api/export/file", params={"kind": "images", "path": path}).status_code == 404
    assert c.get("/api/export/files", params={"kind": "secrets"}).status_code == 404


def test_the_database_is_a_consistent_copy(c, tmp_path):
    got = c.get("/api/export/database")
    assert got.status_code == 200
    (tmp_path / "copy.sqlite").write_bytes(got.content)
    k = sqlite3.connect(tmp_path / "copy.sqlite")
    assert k.execute("SELECT COUNT(*) FROM images").fetchone()[0] == 29


def test_the_database_copy_carries_no_session_key_and_no_account_token(c, tmp_path):
    """The copy leaves this install: nothing in it signs a session here or opens a site's account. Passwords stay
    (as hashes): the import brings them on purpose."""
    con = db.connect()
    db.set_setting(con, prefs.KEY + "comfy.tokens.huggingface", '"hf_secret_value"')
    db.set_setting(con, prefs.KEY + "library.imports.parallel", "3")
    con.execute("INSERT INTO users (name, role, pw_hash, key, created_at) VALUES ('ExportTest', 'user', 'h', 'k', 0)")
    con.commit()
    try:
        got = c.get("/api/export/database")
        assert got.status_code == 200, got.text[:300]
        (tmp_path / "copy.sqlite").write_bytes(got.content)
        k = sqlite3.connect(tmp_path / "copy.sqlite")
        assert k.execute("SELECT COUNT(*) FROM users WHERE key != ''").fetchone()[0] == 0
        assert k.execute("SELECT COUNT(*) FROM users WHERE pw_hash = 'h'").fetchone()[0] == 1
        keys = {r[0] for r in k.execute("SELECT key FROM settings")}
        assert prefs.KEY + "comfy.tokens.huggingface" not in keys and prefs.KEY + "library.imports.parallel" in keys
        assert b"hf_secret_value" not in (tmp_path / "copy.sqlite").read_bytes()
        assert con.execute("SELECT COUNT(*) FROM users WHERE key != ''").fetchone()[0] > 0  # the live database keeps them
    finally:
        con.execute("DELETE FROM settings WHERE key IN (?, ?)", (prefs.KEY + "comfy.tokens.huggingface", prefs.KEY + "library.imports.parallel"))
        con.execute("DELETE FROM users WHERE name = 'ExportTest'")
        con.commit()


def test_artifacts_are_listed_with_their_row_and_read_from_their_hidden_folder(c, monkeypatch):
    root = export.roots()["images"]
    p = root / ".artifacts" / "job-1" / "step.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"a step")
    con = db.connect()
    rid = con.execute("INSERT INTO artifacts (job, kind, label, path) VALUES ('job-1', 'step', 'Before', ?)", (str(p),)).lastrowid
    con.commit()
    try:
        [f] = [f for f in export.files("artifacts") if f["id"] == rid]
        assert f["path"] == ".artifacts/job-1/step.png" and f["job"] == "job-1" and len(f["sha256"]) == 64
        got = c.get("/api/export/file", params={"kind": "artifacts", "path": f["path"]})
        assert got.status_code == 200 and got.content == b"a step"
        assert export.path_of("artifacts", ".artifacts/../images.sqlite") is None and export.path_of("uploads", ".artifacts/job-1/step.png") is None
    finally:
        con.execute("DELETE FROM artifacts WHERE id = ?", (rid,))
        con.commit()
        shutil.rmtree(root / ".artifacts", ignore_errors=True)


def test_the_summary_counts_without_reading_any_file(c, monkeypatch):
    monkeypatch.setattr(export.hashes, "of_file", lambda p: (_ for _ in ()).throw(AssertionError(f"read {p}")))
    assert c.get("/api/export/summary").status_code == 200
