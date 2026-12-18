"""Importing another ComfyShelf, the fetch stage (docs/design/import.md): the files this install lacks come over into
staging folders, checked, and an interrupted fetch goes on where it stopped. Nothing of this install changes."""
import hashlib
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.importing import fetching as fetch
from app.importing.remote import Remote, Unreachable


def entry(path, data, **kw):
    return {"path": path, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), **kw}


FILES = {"a/one.png": b"1" * 3000, "two.png": b"2" * 5000}


class Fake:
    """The other install's files, as Remote.file gives them: going on from what dest has."""

    def __init__(self, files, broken=()):
        self.files, self.broken, self.asked = files, set(broken), []

    def file(self, kind, path, dest, progress):
        self.asked.append(path)
        data = self.files[path]
        if path in self.broken:
            data = b"x" * len(data)
        have = dest.stat().st_size if dest.exists() else 0
        with dest.open("ab") as f:
            for i in range(have, len(data), 1000):
                f.write(data[i:i + 1000])
                progress(len(data[i:i + 1000]))


def todo():
    return {"images": [entry(p, d) for p, d in FILES.items()]}


def test_every_file_comes_over_whole_into_its_staging_folder(tmp_path):
    seen = []
    p = fetch.run(Fake(FILES), todo(), lambda k: tmp_path / k, threading.Event(), seen.append)
    assert (tmp_path / "images/a/one.png").read_bytes() == FILES["a/one.png"] and (tmp_path / "images/two.png").read_bytes() == FILES["two.png"]
    assert not list(tmp_path.rglob("*.part"))
    assert p["done_files"] == p["files"] == 2 and p["done_bytes"] == p["bytes"] == 8000 and seen[-1] == p


def test_a_fetch_started_again_keeps_whole_files_and_goes_on_from_a_part(tmp_path):
    (tmp_path / "images/a").mkdir(parents=True)
    (tmp_path / "images/a/one.png").write_bytes(FILES["a/one.png"])
    (tmp_path / "images/two.png.part").write_bytes(FILES["two.png"][:2000])
    f = Fake(FILES)
    p = fetch.run(f, todo(), lambda k: tmp_path / k, threading.Event(), lambda p: None)
    assert f.asked == ["two.png"] and (tmp_path / "images/two.png").read_bytes() == FILES["two.png"] and p["done_bytes"] == 8000


def test_a_damaged_file_is_not_kept(tmp_path):
    with pytest.raises(Unreachable, match="two.png came over damaged"):
        fetch.run(Fake(FILES, broken=["two.png"]), todo(), lambda k: tmp_path / k, threading.Event(), lambda p: None)
    assert not (tmp_path / "images/two.png").exists() and not (tmp_path / "images/two.png.part").exists()


def test_stop_ends_the_fetch_and_keeps_what_came(tmp_path):
    stop = threading.Event()

    class Stopping(Fake):
        def file(self, kind, path, dest, progress):
            if path == "two.png":
                stop.set()
            super().file(kind, path, dest, progress)

    with pytest.raises(fetch.Stopped):
        fetch.run(Stopping(FILES), todo(), lambda k: tmp_path / k, stop, lambda p: None)
    assert (tmp_path / "images/a/one.png").exists() and not (tmp_path / "images/two.png").exists()


def test_only_the_ticked_kinds_come_and_skipped_answers_leave_differing_files():
    s = {"choices": {"images": True, "models": True, "workflows": True, "uploads": False},
         "questions": [{"id": "models", "answer": "skip"}, {"id": "workflows", "answer": "both"}],
         "fetch": {"images": [{"path": "i"}], "models": [{"path": "new"}, {"path": "same name", "differs": True}],
                   "workflows": [{"path": "w", "differs": True}], "templates": [{"path": "t"}], "uploads": [{"path": "u"}]}}
    got = fetch.wanted(s)
    assert {k: [f["path"] for f in v] for k, v in got.items()} == {"images": ["i"], "models": ["new"], "workflows": ["w"], "templates": ["t"]}


def test_too_little_room_is_said_before_anything_comes(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch.shutil, "disk_usage", lambda p: type("U", (), {"free": 4000})())
    said = fetch.room_needed(todo(), lambda k: tmp_path / k)
    assert len(said) == 1 and "need 0.0 GB" in said[0] and "has 0.0 GB free" in said[0]
    monkeypatch.setattr(fetch.shutil, "disk_usage", lambda p: type("U", (), {"free": 10**9})())
    assert fetch.room_needed(todo(), lambda k: tmp_path / k) == []


# ------------------------------------------------------------------ over the network: a file goes on where it stopped
class _Files(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        data = FILES["two.png"]
        start = int(self.headers.get("Range", "bytes=0-")[6:].split("-")[0] or 0)
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(data) - start))
        self.end_headers()
        self.wfile.write(data[start:])

    def log_message(self, *a):
        pass


def test_an_interrupted_file_is_asked_for_from_where_it_stopped(tmp_path, monkeypatch):
    monkeypatch.setenv("no_proxy", "*")
    s = HTTPServer(("127.0.0.1", 0), _Files)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        dest = tmp_path / "two.png.part"
        dest.write_bytes(FILES["two.png"][:1234])
        got = []
        Remote(f"127.0.0.1:{s.server_port}").file("images", "two.png", dest, got.append)
        assert dest.read_bytes() == FILES["two.png"] and sum(got) == 5000 - 1234
    finally:
        s.shutdown()
        s.server_close()
