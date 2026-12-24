"""Importing another ComfyShelf, the look stage (notes/design/import.md): what an import would bring is counted against
this install, with the questions that apply. Nothing here changes."""
import json
import sqlite3
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TMP
from app import db, export, prefs, users
from app.importing import look, match
from app.importing.remote import Remote, Unreachable
from tests.samples import make_demo


@pytest.fixture(scope="module")
def theirs(tmp_path_factory):
    """A library of 29 images, scanned: its database copied and its file lists taken, as the look stage gets them.
    Its folder starts empty: the run's earlier tests file copies of their own there (filed after they end, at times)."""
    import shutil
    shutil.rmtree(TMP / "images", ignore_errors=True)
    make_demo(TMP / "images")
    db._local.__dict__.clear()
    import app.web as web
    from app import context
    db.init(context.settings.db_path)
    prefs.forget()
    for k, v in (("library.scan.min_age", 0), ("library.scan.every_minutes", 0), ("gallery.scores.on", False)):
        prefs.put(k, v)  # no rescan of its own: the files stay where the next test's demo library writes them again
    with TestClient(web.app) as client:
        client.post("/api/jobs/scan")
        for _ in range(200):
            if not client.get("/api/jobs").json()["running"]:
                break
            time.sleep(0.05)
        folder = tmp_path_factory.mktemp("theirs")
        export.database_copy(folder / "theirs.sqlite")
        manifests = {k: export.files(k) for k in look.FILE_KINDS}
        yield folder, manifests, client


@pytest.fixture
def src(theirs, tmp_path):
    folder, _, _ = theirs
    shutil.copy(folder / "theirs.sqlite", tmp_path / "theirs.sqlite")
    c = look.open_source(tmp_path / "theirs.sqlite")
    yield c
    c.close()


@pytest.fixture
def empty_here(tmp_path):
    """This install, new: nothing imported yet."""
    from app import context
    db._local.__dict__.clear()
    db.init(tmp_path / "here.sqlite")
    yield
    db._local.__dict__.clear()
    db.init(context.settings.db_path)


def test_a_new_install_would_fetch_every_image_and_ask_nothing(theirs, src, empty_here):
    _, manifests, _ = theirs
    p = look.plan({"queued": 0, "packs": []}, src, manifests)
    assert p["kinds"]["images"] == {"n": 29, "fetch": 29, "bytes": sum(f["size"] for f in manifests["images"])}
    assert p["questions"] == [] and len(p["fetch"]["images"]) == 29
    assert p["choices"]["images"] and not p["choices"]["queue"] and not p["choices"]["trash"]


def test_the_same_install_would_fetch_nothing(theirs, src):
    _, manifests, _ = theirs
    p = look.plan({"queued": 0, "packs": []}, src, manifests)
    assert p["kinds"]["images"]["fetch"] == 0 and p["questions"] == []


def test_a_kind_with_nothing_to_import_is_not_ticked(theirs, src):
    _, manifests, _ = theirs
    p = look.plan({"queued": 0, "packs": []}, src, manifests)
    assert p["kinds"]["queue"]["n"] == 0 and not p["choices"]["queue"]
    assert p["kinds"]["times"]["n"] == 0 and not p["choices"]["times"]


def test_a_user_on_both_sides_asks_whether_they_are_the_same_person(theirs, src, request):
    _, manifests, _ = theirs
    here = db.connect()
    users.create_user(here, "Ana")
    request.addfinalizer(lambda: (here.execute("DELETE FROM profiles WHERE slug = ':ana:'"), here.execute("DELETE FROM users WHERE name = 'Ana'"), here.commit()))
    src.execute("INSERT INTO users (name, role, key, created_at) VALUES ('ana', 'user', 'k', 0)")
    src.execute("INSERT INTO users (name, role, key, created_at) VALUES ('Bo', 'user', 'k', 0)")
    p = look.plan({"queued": 0, "packs": []}, src, manifests)
    q = next(q for q in p["questions"] if q["id"] == "users")
    assert q["items"] == ["ana"] and q["answer"] == "same"
    assert p["kinds"]["users"] == {"n": 2, "new": 1}
    ana = src.execute("SELECT id FROM users WHERE name = 'ana'").fetchone()[0]
    assert match.users(src)[ana] == users.user_by_name(here, "Ana")["id"] and match.users(src, same=False)[ana] is None


def test_different_stars_on_the_same_image_ask_which_to_keep_and_tags_are_combined(theirs, src):
    _, manifests, _ = theirs
    here = db.connect()
    sha = manifests["images"][0]["sha256"]
    root_space = users.own_profile(here, users.root(here))["id"]
    their_root = src.execute("SELECT p.id FROM profiles p JOIN users u ON u.id = p.owner WHERE u.role = 'root'").fetchone()[0]
    for c, space, stars, tag in ((here, root_space, 5, "cafe"), (src, their_root, 2, "street")):
        c.execute("INSERT OR REPLACE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, 'stars', 'image', ?, ?, 0)", (space, sha, stars))
        c.execute("INSERT OR REPLACE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, 'tags', 'image', ?, ?, 0)", (space, sha, tag))
    here.commit()
    try:
        assert match.differing_values(src) == [(root_space, "stars", "image", sha)]
        q = next(q for q in look.plan({"queued": 0, "packs": []}, src, manifests)["questions"] if q["id"] == "details")
        assert q["n"] == 1 and q["answer"] == "ours"
    finally:
        here.execute("DELETE FROM attribute_values WHERE target = ?", (sha,))
        here.commit()


def test_an_attribute_defined_differently_asks_which_to_keep(src):
    here = db.connect()
    here.execute("INSERT OR REPLACE INTO attribute_defs (id, def, at) VALUES ('style', ?, 0)", (json.dumps({"label": "Style", "type": "choice", "options": {"choices": ["a"]}}),))
    here.commit()
    src.execute("INSERT INTO attribute_defs (id, def, at) VALUES ('style', ?, 0)", (json.dumps({"label": "Style", "type": "number", "options": {}}),))
    src.execute("INSERT INTO attribute_defs (id, def, at) VALUES ('mood', ?, 0)", (json.dumps({"label": "Mood", "type": "text", "options": {}}),))
    try:
        assert match.differing_attributes(src) == ["style"]
    finally:
        here.execute("DELETE FROM attribute_defs WHERE id = 'style'")
        here.commit()


def test_files_are_matched_by_path_and_content():
    ours = [{"path": "a.safetensors", "size": 3, "sha256": "x"}, {"path": "b.safetensors", "size": 3, "sha256": "y"}]
    theirs = [{"path": "a.safetensors", "size": 3, "sha256": "x"}, {"path": "b.safetensors", "size": 3, "sha256": "z"},
              {"path": "c.safetensors", "size": 9, "sha256": "w"}]
    got = look.compare_files(theirs, ours)
    assert [f["path"] for f in got["new"]] == ["c.safetensors"]
    assert [f["path"] for f in got["same"]] == ["a.safetensors"]
    assert [f["path"] for f in got["differ"]] == ["b.safetensors"]


def test_the_other_database_is_brought_up_to_date_without_a_backup_beside_this_one(theirs, tmp_path, monkeypatch):
    folder, _, _ = theirs
    shutil.copy(folder / "theirs.sqlite", tmp_path / "older.sqlite")
    from app import migrations
    later = [*migrations.steps(), lambda c: c.execute("CREATE TABLE later (x)")]  # a version this copy has not had
    monkeypatch.setattr(migrations, "steps", lambda: later)
    backups = []
    monkeypatch.setattr(db, "_backup", lambda c, v: backups.append(v))
    c = look.open_source(tmp_path / "older.sqlite")
    assert c.execute("PRAGMA user_version").fetchone()[0] == len(later) and c.execute("SELECT COUNT(*) FROM later").fetchone()[0] == 0
    assert backups == []


# ------------------------------------------------------------------ reaching the other install
class _Stub(BaseHTTPRequestHandler):
    answers: dict = {}

    def _answer(self):
        code, body, headers = self.answers.get(self.path.split("?")[0], (404, b"{}", {}))
        self.send_response(code)
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = _answer

    def log_message(self, *a):
        pass


@pytest.fixture
def stub(monkeypatch):
    monkeypatch.setenv("no_proxy", "*")
    monkeypatch.setenv("NO_PROXY", "*")
    s = HTTPServer(("127.0.0.1", 0), _Stub)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"127.0.0.1:{s.server_port}"
    s.shutdown()
    s.server_close()


def test_signing_in_keeps_the_session_for_the_fetch(stub):
    _Stub.answers = {"/api/access/sign-in": (200, b"{}", {"Set-Cookie": "shelf=abc; HttpOnly; Path=/"}),
                     "/api/export/summary": (200, b'{"version": 1}', {})}
    r = Remote(stub)
    assert r.sign_in("pw") == "shelf=abc" and r.summary() == {"version": 1}


@pytest.mark.parametrize("path, code, said", [
    ("/api/access/sign-in", 401, "password for the other ComfyShelf is wrong"),
    ("/api/access/sign-in", 403, "must be open to this machine"),
    ("/api/export/summary", 404, "too old to be imported"),
])
def test_what_went_wrong_is_said(stub, path, code, said):
    _Stub.answers = {"/api/access/sign-in": (200, b"{}", {})} | {path: (code, b"{}", {})}
    r = Remote(stub)
    with pytest.raises(Unreachable, match=said):
        r.sign_in("pw")
        r.summary()


def test_an_address_where_nothing_answers_says_so(monkeypatch):
    monkeypatch.setenv("no_proxy", "*")
    with pytest.raises(Unreachable, match="Nothing answers at http://127.0.0.1:9"):
        Remote("127.0.0.1:9").sign_in("pw")


def test_an_address_that_never_answers_is_said_after_a_few_seconds_not_a_request_timeout(monkeypatch):
    """A machine that drops what is sent to it (an old address, now another device's): one brief try, no request."""
    from app.importing import remote
    monkeypatch.setenv("no_proxy", "*")
    tries = []

    def silent(addr, timeout):
        tries.append((addr, timeout))
        raise TimeoutError

    monkeypatch.setattr(remote.socket, "create_connection", silent)
    monkeypatch.setattr(remote.urllib.request, "urlopen", lambda *a, **k: pytest.fail("a request was sent"))
    r = Remote("192.168.0.108:8865")
    with pytest.raises(Unreachable, match="Nothing answers at http://192.168.0.108:8865"):
        r.sign_in("pw")
    assert tries == [(("192.168.0.108", 8865), remote.CONNECT)] and remote.CONNECT <= 5


# ------------------------------------------------------------------ the page's routes
@pytest.fixture
def other(theirs, stub):
    """The other install, as the stub serves it: what this one's export routes answered."""
    folder, manifests, client = theirs
    files = {f"/api/export/files?kind={k}": manifests[k] for k in look.FILE_KINDS}
    _Stub.answers = {"/api/access/sign-in": (200, b"{}", {"Set-Cookie": "shelf=abc; Path=/"}),
                     "/api/export/summary": (200, client.get("/api/export/summary").content, {}),
                     "/api/export/database": (200, (folder / "theirs.sqlite").read_bytes(), {})}
    _Stub.files = files
    yield stub, client
    from app import importing
    importing.forget()


def _files_answer(self):
    k = self.path.split("kind=")[-1]
    body = json.dumps({"kind": k, "files": _Stub.files.get(f"/api/export/files?kind={k}", [])}).encode()
    self.send_response(200)
    self.end_headers()
    self.wfile.write(body)


def _settle(client, stage="checking"):
    for _ in range(200):
        s = client.get("/api/import").json()
        if s["stage"] != stage:
            return s
        time.sleep(0.05)
    raise AssertionError("the import did not move on")


def test_checking_another_install_counts_what_would_come_and_keeps_the_choices(other, monkeypatch):
    address, client = other
    monkeypatch.setattr(_Stub, "do_GET", lambda self: _files_answer(self) if self.path.startswith("/api/export/files") else self._answer())
    started = client.post("/api/import/check", json={"address": address, "password": "pw"})
    assert started.status_code == 200 and started.json()["stage"] in ("checking", "ready")
    s = _settle(client)
    assert s["stage"] == "ready", s
    assert s["kinds"]["images"]["n"] == 29 and s["kinds"]["images"]["fetch"] == 0 and "cookie" not in s
    got = client.put("/api/import/choices", json={"choices": {"images": False, "queue": True}}).json()
    assert got["choices"]["images"] is False and got["choices"]["queue"] is False  # nothing queued there
    assert client.get("/api/import").json()["choices"]["images"] is False


def _summary_with(client, **changes) -> bytes:
    return json.dumps({**client.get("/api/export/summary").json(), **changes}).encode()


def test_a_newer_install_is_imported_unless_its_newer_migrations_change_what_an_import_reads(other, monkeypatch, tmp_path):
    from app import export
    address, client = other
    monkeypatch.setattr(_Stub, "do_GET", lambda self: _files_answer(self) if self.path.startswith("/api/export/files") else self._answer())
    folder = _Stub.answers["/api/export/database"][1]
    newer = tmp_path / "newer.sqlite"
    newer.write_bytes(folder)
    c = sqlite3.connect(newer)
    c.execute(f"PRAGMA user_version = {export.version() + 3}")  # three migrations this install has not had
    c.execute("CREATE TABLE later (x)")
    c.commit()
    c.close()
    _Stub.answers["/api/export/database"] = (200, newer.read_bytes(), {})
    _Stub.answers["/api/export/summary"] = (200, _summary_with(client, version=export.version() + 3), {})
    client.post("/api/import/check", json={"address": address, "password": "pw"})
    s = _settle(client)
    assert s["stage"] == "ready", s
    _Stub.answers["/api/export/summary"] = (200, _summary_with(client, version=export.version() + 3, import_version=export.version() + 2), {})
    client.post("/api/import/check", json={"address": address, "password": "pw"})
    s = _settle(client)
    assert s["stage"] == "failed" and "changed how its library is imported" in s["error"]


def test_an_older_install_without_a_kind_of_file_has_none_of_it(other, monkeypatch):
    address, client = other
    asked = []
    monkeypatch.setattr(_Stub, "do_GET", lambda self: (asked.append(self.path), _files_answer(self)) if self.path.startswith("/api/export/files") else self._answer())
    summary = client.get("/api/export/summary").json()
    del summary["kinds"]["artifacts"]
    _Stub.answers["/api/export/summary"] = (200, json.dumps(summary).encode(), {})
    client.post("/api/import/check", json={"address": address, "password": "pw"})
    assert _settle(client)["stage"] == "ready"
    assert not any("kind=artifacts" in p for p in asked)


def test_a_wrong_password_is_said_on_the_page(other):
    address, client = other
    _Stub.answers["/api/access/sign-in"] = (401, b"{}", {})
    client.post("/api/import/check", json={"address": address, "password": "nope"})
    s = _settle(client)
    assert s["stage"] == "failed" and "password" in s["error"] and s["failed"] == "checking"


def test_an_answer_a_question_does_not_offer_is_refused(other, monkeypatch):
    address, client = other
    monkeypatch.setattr(_Stub, "do_GET", lambda self: _files_answer(self) if self.path.startswith("/api/export/files") else self._answer())
    client.post("/api/import/check", json={"address": address, "password": "pw"})
    _settle(client)
    from app import importing
    importing.update(questions=[{"id": "models", "about": "models", "items": ["a"], "answers": ["both", "skip"], "answer": "both"}])
    assert client.put("/api/import/choices", json={"answers": {"models": "theirs"}}).status_code == 400
    assert client.put("/api/import/choices", json={"answers": {"models": "skip"}}).json()["questions"][0]["answer"] == "skip"


def test_forgetting_an_import_leaves_nothing_of_it(other):
    _, client = other
    from app import importing
    importing.update(stage="ready", kinds={}, choices={}, questions=[])
    assert client.delete("/api/import").json() == {"ok": True}
    assert client.get("/api/import").json() is None and not importing.folder().exists()


def test_importing_fetches_then_merges_and_leaves_nothing_behind(other, monkeypatch):
    import hashlib
    from app import importing
    address, client = other
    monkeypatch.setattr(_Stub, "do_GET", lambda self: _files_answer(self) if self.path.startswith("/api/export/files") else self._answer())
    client.post("/api/import/check", json={"address": address, "password": "pw"})
    _settle(client)
    data = b"picture" * 100
    _Stub.answers["/api/export/file"] = (200, data, {})
    importing.update(fetch={"images": [{"path": ":root:/new.png", "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}]},
                     choices={**client.get("/api/import").json()["choices"], "images": True})
    assert client.post("/api/import/start").json()["stage"] in ("fetching", "applying", "done")
    s = _settle(client, "fetching")
    s = _settle(client, "applying") if s["stage"] == "applying" else s
    assert s["stage"] == "done", s
    assert s["progress"]["done_files"] == s["progress"]["files"] == 1
    assert s["applied"]["images"] == 0  # the same install: every picture is here already
    assert not (importing.staging("images") / ":root:/new.png").exists() and not (importing.folder() / "theirs.sqlite").exists()
    assert client.post("/api/import/start").status_code == 400  # done: a new check comes first


def test_stop_ends_a_check_at_once_and_what_the_check_says_later_is_dropped(other, monkeypatch):
    """A check waiting on a machine that never answers: Stop gives the page back at once, a new check can start, and
    the first one, answering at last, changes nothing."""
    import threading
    from app.importing import remote
    address, client = other
    monkeypatch.setattr(_Stub, "do_GET", lambda self: _files_answer(self) if self.path.startswith("/api/export/files") else self._answer())
    release, real = threading.Event(), remote.Remote.sign_in
    calls = []

    def waits(self, password):
        calls.append(password)
        if len(calls) == 1:
            release.wait(10)
            raise Unreachable("The other ComfyShelf did not answer.")
        return real(self, password)

    monkeypatch.setattr(remote.Remote, "sign_in", waits)
    assert client.post("/api/import/check", json={"address": address, "password": "pw"}).json()["stage"] == "checking"
    stopped = client.post("/api/import/stop").json()
    assert stopped["stage"] == "failed" and stopped["error"] is None
    client.post("/api/import/check", json={"address": address, "password": "pw2"})
    assert _settle(client)["stage"] == "ready"
    release.set()
    time.sleep(0.3)
    s = client.get("/api/import").json()
    assert s["stage"] == "ready" and s["error"] is None  # the first check's "did not answer" came too late


def test_nothing_can_be_imported_before_a_check(other):
    _, client = other
    assert client.post("/api/import/start").status_code == 400


def test_without_a_password_a_root_password_there_is_asked_for(stub):
    _Stub.answers = {"/api/export/summary": (401, b"{}", {})}
    with pytest.raises(Unreachable, match="has a root password"):
        Remote(stub).summary()


def test_the_command_checks_asks_and_imports_through_this_install_s_page(other, monkeypatch, capsys):
    """./shelf import ADDRESS: python -m app import, which asks this install's own page (here: the test client)."""
    import io
    from app.importing import cli
    address, client = other
    monkeypatch.setattr(_Stub, "do_GET", lambda self: _files_answer(self) if self.path.startswith("/api/export/files") else self._answer())

    class ViaClient(cli.Here):
        def __init__(self, port):
            pass

        def call(self, method, path, body=None):
            r = client.request(method, path, json=body)
            if r.status_code >= 400:
                raise SystemExit(r.json().get("detail"))
            return r.json()

    monkeypatch.setattr(cli, "Here", ViaClient)
    monkeypatch.setattr("sys.stdin", io.StringIO("pw\n"))  # no terminal: the password from the input, the suggested answers
    assert cli.run(0, address, "images,details", "queue") == 0
    out = capsys.readouterr().out
    assert "[x] Images and videos" in out and "[ ] Models" in out and "Import finished. Everything was here already." in out
    assert client.get("/api/import").json() is None


def test_the_command_refuses_a_kind_it_does_not_know():
    from app.importing import cli
    with pytest.raises(SystemExit, match="Unknown kinds: pictures"):
        cli.kinds_of("images,pictures")


@pytest.mark.parametrize("path", ["../outside.txt", "/tmp/abs.txt", "a/../../b.txt", "a//b.txt", ".hidden/x.txt", "a\\..\\b.txt", "a\0b"])
def test_a_list_with_a_path_outside_its_folder_refuses_the_import(other, monkeypatch, path):
    """A list comes over the network: one path outside its folder and nothing is kept, with a sentence on the page."""
    address, client = other
    _Stub.files = {**_Stub.files, "/api/export/files?kind=uploads": [{"path": path, "size": 3, "sha256": "a" * 64}]}
    monkeypatch.setattr(_Stub, "do_GET", lambda self: _files_answer(self) if self.path.startswith("/api/export/files") else self._answer())
    client.post("/api/import/check", json={"address": address, "password": "pw"})
    s = _settle(client)
    assert s["stage"] == "failed" and "outside its folders" in s["error"]
    from app import importing
    assert not (importing.folder() / "manifests.json").exists()


def test_a_space_or_a_node_pack_that_ComfyShelf_would_not_write_refuses_the_import(other, monkeypatch):
    from app.importing import paths
    with pytest.raises(paths.BadList):
        paths.check_lists({"images": [{"path": "default/a.png", "size": 1, "sha256": "b" * 64, "space": ".."}]})
    with pytest.raises(paths.BadList):
        paths.check_packs([{"url": "file:///etc", "commit": "abc1234"}])
    with pytest.raises(paths.BadList):
        paths.check_packs([{"url": "https://github.com/a/b", "commit": "main; rm -rf /"}])
    paths.check_packs([{"url": "https://github.com/ltdrdata/ComfyUI-Impact-Pack", "commit": "a" * 40}])
    paths.check_lists({"trash": [{"path": ".trash/default/a.png", "size": 1, "sha256": "c" * 64, "space": "default"}]})
    paths.check_lists({"models": [{"path": "checkpoints/big.safetensors", "size": 7 * 2**30, "sha256": None}]})  # not hashed there yet


def test_a_write_outside_its_folder_is_refused_even_through_a_link(tmp_path):
    from app.importing import paths
    (tmp_path / "root").mkdir()
    (tmp_path / "root" / "link").symlink_to(tmp_path)
    assert paths.under(tmp_path / "root", "a/b.png") == tmp_path / "root" / "a" / "b.png"
    for rel in ("../x", "link/x", "/etc/passwd"):
        with pytest.raises(paths.BadList):
            paths.under(tmp_path / "root", rel)


@pytest.mark.parametrize("typed, sent", [
    ("192.168.0.108:8865", "http://192.168.0.108:8865"), ("ai.local:8865", "http://ai.local:8865"), ("ai", "http://ai"),
    ("100.101.102.103", "http://100.101.102.103"), ("box.tailab3289.ts.net", "http://box.tailab3289.ts.net"),
    ("[::1]:8865", "http://[::1]:8865"), ("shelf.example.com", "https://shelf.example.com"), ("8.8.8.8:8865", "https://8.8.8.8:8865"),
    ("http://shelf.example.com/", "http://shelf.example.com")])
def test_an_address_without_a_scheme_is_https_outside_this_network(typed, sent):
    assert Remote(typed).address == sent


def test_plain_http_to_an_address_outside_this_network_is_refused(monkeypatch):
    from app.importing import remote
    monkeypatch.setattr(remote.socket, "getaddrinfo", lambda host, port: [(0, 0, 0, "", ("93.184.216.34", 0))])
    with pytest.raises(Unreachable, match="needs https"):
        Remote("http://shelf.example.com").check_secure()
    monkeypatch.setattr(remote.socket, "getaddrinfo", lambda host, port: [(0, 0, 0, "", ("192.168.1.5", 0))])
    Remote("http://box.example.com").check_secure()  # a name of this network's own: plain http is fine
    Remote("http://127.0.0.1:9").check_secure()


def test_the_lists_as_the_export_route_sends_them_pass_the_check():
    """The route sends every field of a file, a kind without spaces with "space": null: that is a good list."""
    from fastapi.encoders import jsonable_encoder
    from app.importing import paths
    from app.schemas.export import ExportFiles
    sent = lambda kind, files: jsonable_encoder(ExportFiles(kind=kind, files=files))["files"]  # noqa: E731
    paths.check_lists({"uploads": sent("uploads", [{"path": "a.png", "size": 1, "sha256": "d" * 64}]),
                       "models": sent("models", [{"path": "checkpoints/x.safetensors", "size": 9, "sha256": None}]),
                       "images": sent("images", [{"path": "default/a.png", "size": 1, "sha256": "e" * 64, "space": "default"}])})
    with pytest.raises(paths.BadList):
        paths.check_lists({"images": sent("images", [{"path": "default/a.png", "size": 1, "sha256": "e" * 64}])})  # an image needs its space
