"""app/input_folder.py: the engine's input folder cleaned after the jobs that used it, files put back from where
they came from when a job needs them again, and what nothing needs swept once old enough."""
import json
import os
import time

import pytest

from app import context, db, engine_files, input_folder, jobqueue, prefs


class Engine:
    """A stand-in engine whose input folder this process can write."""

    def __init__(self, there):
        self.there, self.sent = there, []

    def _own(self, folder):
        return self.there if folder == "input" else None

    def upload(self, data, name, mime="image/png", overwrite=True):
        (self.there / name).parent.mkdir(parents=True, exist_ok=True)
        (self.there / name).write_bytes(data)
        self.sent.append(name)
        return name

    def upload_image(self, path, name):
        return self.upload(path.read_bytes(), name)


@pytest.fixture
def engine(tmp_path, monkeypatch):
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    there = tmp_path / "input"
    there.mkdir()
    e = Engine(there)
    monkeypatch.setattr(context, "comfy_client", e)
    return e, tmp_path


def _job(c, jid, state, names, inputs=None):
    graph = {str(i): {"class_type": "LoadImage", "inputs": {"image": n + (" [input]" if i % 2 else "")}} for i, n in enumerate(names)}
    c.execute("INSERT INTO queue (id, position, state, graph, created_at, profile, inputs) VALUES (?, ?, ?, ?, ?, 0, ?)",
              (jid, time.time(), state, json.dumps(graph), time.time(), json.dumps(inputs) if inputs else None))
    c.commit()
    return graph


def test_a_job_s_files_go_when_it_ends_unless_a_waiting_job_needs_them_and_come_back_when_one_does(engine):
    e, tmp = engine
    c = db.connect()
    lib = tmp / "library" / "a.png"
    lib.parent.mkdir()
    lib.write_bytes(b"picture a")
    e.upload_image(lib, "shelf-a.png")
    engine_files.record(c, "input", ["shelf-a.png"], 0, source=str(lib))
    e.upload(b"picture b", "shelf-b.png")
    engine_files.record(c, "input", ["shelf-b.png"], 0, source=str(lib))
    _job(c, "j1", "done", ["shelf-a.png", "shelf-b.png"])
    _job(c, "j2", "waiting", ["shelf-b.png"])
    assert input_folder.after_job(c, "j1") == 1
    assert not (e.there / "shelf-a.png").exists() and (e.there / "shelf-b.png").exists()  # b: still needed
    graph = _job(c, "j3", "waiting", ["shelf-a.png"])
    jobqueue.hand_in(c, c.execute("SELECT * FROM queue WHERE id = 'j3'").fetchone(), e)
    assert (e.there / "shelf-a.png").read_bytes() == b"picture a"  # put back from the library
    assert input_folder.named(graph) == {"shelf-a.png"}


def test_a_file_uploaded_on_the_canvas_stays_until_old_unless_the_library_has_its_bytes(engine):
    e, tmp = engine
    c = db.connect()
    e.upload(b"from my computer", "photo.png")  # nothing here holds these bytes: kept after the job
    engine_files.record(c, "input", ["photo.png"], 0)
    _job(c, "j1", "done", ["photo.png"])
    assert input_folder.after_job(c, "j1") == 0 and (e.there / "photo.png").exists()
    (e.there / "clipspace").mkdir()
    (e.there / "clipspace" / "mask.png").write_bytes(b"ComfyUI's own")
    assert input_folder.sweep(c) == 0  # young: left
    old = time.time() - 25 * 3600
    for f in (e.there / "photo.png", e.there / "clipspace" / "mask.png"):
        os.utime(f, (old, old))
    assert input_folder.sweep(c) == 2 and not list(e.there.iterdir())  # old and needed by nothing: gone, the empty folder too


def test_nothing_is_removed_with_the_setting_off_or_while_a_waiting_job_names_it(engine):
    e, _ = engine
    c = db.connect()
    e.upload(b"x", "keep.png")
    old = time.time() - 48 * 3600
    os.utime(e.there / "keep.png", (old, old))
    _job(c, "w", "waiting", ["keep.png"])
    assert input_folder.sweep(c) == 0
    prefs.put("library.input.clean", False)
    c.execute("UPDATE queue SET state = 'done'")
    c.commit()
    assert input_folder.sweep(c) == 0 and input_folder.after_job(c, "w") == 0 and (e.there / "keep.png").exists()
