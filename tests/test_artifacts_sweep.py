"""Artifacts nothing holds any more are let go (artifacts.sweep): a job with no image in the library and not in
line, after a grace period; files in the artifacts folder no artifact names."""
import os
import time
from types import SimpleNamespace

from app import artifacts, db


def _artifact(c, root, job: str, name: str, made: float):
    p = root / ".artifacts" / job / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x")
    c.execute("INSERT INTO artifacts (job, kind, label, path, made_at) VALUES (?, 'input', 'Started from', ?, ?)", (job, str(p), made))
    return p


def test_artifacts_without_an_image_or_a_job_in_line_go_after_a_while(tmp_path):
    db.release()
    db.init(tmp_path / "t.sqlite")
    c = db.connect()
    settings = SimpleNamespace(scan_dirs=[tmp_path / "out"])
    old, now = time.time() - 2 * artifacts.GRACE, time.time()
    gone = _artifact(c, settings.scan_dirs[0], "deleted", "a.png", old)      # its video deleted
    held = _artifact(c, settings.scan_dirs[0], "kept", "b.png", old)         # its video still in the library
    waiting = _artifact(c, settings.scan_dirs[0], "waiting", "c.png", old)   # its job still in line
    fresh = _artifact(c, settings.scan_dirs[0], "fresh", "d.png", now)       # its job just ended: its image on its way
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path, job) VALUES ('s', 1, 1, '/v.mp4', 'kept')")
    c.execute("INSERT INTO queue (id, position, state, graph, created_at) VALUES ('waiting', 0, 'waiting', '{}', 0)")
    stray = settings.scan_dirs[0] / ".artifacts" / "nojob" / "e.png"  # a file no artifact names
    stray.parent.mkdir(parents=True)
    stray.write_bytes(b"x")
    os.utime(stray, (old, old))
    (gone.parent / ".a.thumb.webp").write_bytes(b"t")
    c.commit()
    assert artifacts.sweep(c, settings) == 2
    assert not gone.exists() and not gone.parent.exists() and not stray.parent.exists()
    assert held.exists() and waiting.exists() and fresh.exists()
    assert sorted(r[0] for r in c.execute("SELECT job FROM artifacts")) == ["fresh", "kept", "waiting"]
