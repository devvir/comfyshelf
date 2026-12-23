"""A result's artifacts are what its job loaded, each with the way to it (artifacts.keep_input): New task made again
from a video brings what that video was made from, never the video it was opened from."""
from types import SimpleNamespace

from app import artifacts, db


def _setup(tmp_path):
    db.release()
    db.init(tmp_path / "t.sqlite")
    out = tmp_path / "out"
    (out / ".artifacts").mkdir(parents=True)
    return db.connect(), SimpleNamespace(scan_dirs=[out]), out


def _art(c, out, job, kind, label, name, ord_):
    p = out / ".artifacts" / job / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(name.encode())
    c.execute("INSERT INTO artifacts (job, kind, label, ord, path, sha256, profile) VALUES (?, ?, ?, ?, ?, ?, 0)", (job, kind, label, ord_, str(p), name))
    return str(p)


def _list(c, job):
    return [(r["label"], r["kind"], r["path"].rsplit("/", 1)[-1]) for r in c.execute("SELECT * FROM artifacts WHERE job = ? ORDER BY ord, id", (job,))]


def test_a_picture_brings_its_own_artifacts_before_it(tmp_path):
    c, settings, out = _setup(tmp_path)
    _art(c, out, "enh", "original", "Original", "orig.png", 1)  # the picture was enhanced: its original
    pic = out / "pic.png"
    pic.write_bytes(b"p")
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path, job) VALUES ('pp', 1, 1, ?, 'enh')", (str(pic),))
    assert artifacts.keep_input(c, settings, "vid", str(pic), 0)
    assert _list(c, "vid") == [("Original", "original", "orig.png"), ("Started from", "input", "input-pp.png")]
    assert not artifacts.keep_input(c, settings, "vid", str(pic), 0)  # once


def test_a_video_before_an_extension_brings_the_way_to_it_and_not_what_came_after(tmp_path):
    c, settings, out = _setup(tmp_path)
    _art(c, out, "ext", "input", "Started from", "start.png", 1)
    before = _art(c, out, "ext", "extended", "Before extending", "v1.mp4", 2)
    _art(c, out, "ext", "step", "Before upscale", "after.png", 3)  # made on the way of the extension itself: not the new one's
    assert artifacts.keep_input(c, settings, "again", before, 0)
    assert _list(c, "again") == [("Started from", "input", "start.png"), ("Before extending", "extended", "v1.mp4")]
    assert not artifacts.keep_input(c, settings, "again", before, 0)
