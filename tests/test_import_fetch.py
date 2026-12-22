"""Importing another ComfyShelf, the fetch stage (notes/design/import.md): the files this install lacks come over into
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

    def __init__(self, files, broken=(), down=()):
        self.files, self.broken, self.down, self.asked = files, set(broken), set(down), []

    def file(self, kind, path, dest, progress):
        self.asked.append(path)
        if path in self.down:
            raise Unreachable("The other ComfyShelf did not answer.")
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


def test_a_file_that_changed_there_since_the_check_is_left_out_and_counted(tmp_path):
    """Not what the check listed, even fetched again from the start: it changed on the other install. The rest come."""
    f = Fake(FILES, broken=["two.png"])
    p = fetch.run(f, todo(), lambda k: tmp_path / k, threading.Event(), lambda p: None)
    assert not (tmp_path / "images/two.png").exists() and not (tmp_path / "images/two.png.part").exists()
    assert (tmp_path / "images/a/one.png").exists() and p["changed"] == 1 and f.asked.count("two.png") == 2
    assert p["done_files"] == p["files"] and p["done_bytes"] == p["bytes"]


def test_a_stale_part_from_an_earlier_fetch_is_fetched_again_from_the_start(tmp_path):
    (tmp_path / "images").mkdir(parents=True)
    (tmp_path / "images/two.png.part").write_bytes(b"old!" * 500)
    p = fetch.run(Fake(FILES), todo(), lambda k: tmp_path / k, threading.Event(), lambda p: None)
    assert (tmp_path / "images/two.png").read_bytes() == FILES["two.png"] and p["changed"] == 0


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


def test_several_files_come_at_once(tmp_path):
    """Many small files are not one wait each: with 4 at once, 8 files that take 0.2 s each take about 0.4 s."""
    import time
    files = {f"{i}.png": bytes([i]) * 100 for i in range(8)}

    class Slow(Fake):
        def file(self, kind, path, dest, progress):
            time.sleep(0.2)
            super().file(kind, path, dest, progress)

    t = time.monotonic()
    p = fetch.run(Slow(files), {"images": [entry(k, v) for k, v in files.items()]}, lambda k: tmp_path / k, threading.Event(), lambda p: None, parallel=4)
    assert p["done_files"] == 8 and time.monotonic() - t < 1.2
    assert all((tmp_path / "images" / k).read_bytes() == v for k, v in files.items())


def test_a_failure_while_others_come_stops_the_fetch_and_says_why(tmp_path):
    files = {f"{i}.png": bytes([i]) * 100 for i in range(6)}
    with pytest.raises(Unreachable, match="did not answer"):
        fetch.run(Fake(files, down=["3.png"]), {"images": [entry(k, v) for k, v in files.items()]}, lambda k: tmp_path / k, threading.Event(), lambda p: None, parallel=3)


def test_an_import_stopped_by_a_restart_goes_on_when_comfyshelf_starts(tmp_path, monkeypatch):
    import json as _json

    from app import importing
    monkeypatch.setattr(importing, "folder", lambda: tmp_path)
    monkeypatch.setattr(importing, "_tell", lambda: None)
    went: list[str] = []
    monkeypatch.setattr(importing, "start", lambda: went.append(importing._saved()["stage"]) or {})
    for stage in (importing.FETCHING, importing.APPLYING):  # fetching goes on from its files; merging adds nothing twice
        (tmp_path / "state.json").write_text(_json.dumps({"stage": stage, "kinds": {}, "fetched": stage == importing.APPLYING}))
        assert importing.resume()
    assert went == [importing.READY, importing.READY]  # as Import pressed again
    (tmp_path / "state.json").write_text(_json.dumps({"stage": importing.CHECKING}))
    assert not importing.resume()  # a check: its password is not kept
    assert importing.state()["error"] == "ComfyShelf restarted while the import was checking the other ComfyShelf. Check it again."

    def no_room():
        raise ValueError("Not enough room for the images.")
    monkeypatch.setattr(importing, "start", no_room)
    (tmp_path / "state.json").write_text(_json.dumps({"stage": importing.FETCHING, "kinds": {}}))
    assert not importing.resume()
    assert (importing.state()["stage"], importing.state()["error"]) == (importing.FAILED, "Not enough room for the images.")
