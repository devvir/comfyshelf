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


def test_artifacts_without_an_image_or_a_job_in_line_go_after_a_while(tmp_path, monkeypatch):
    from app import extensions
    monkeypatch.setattr(extensions, "of", lambda what: [])  # (this database has no tables of theirs)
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


def test_an_artifact_deleted_takes_its_file_unless_another_job_s_chain_uses_it(tmp_path, monkeypatch):
    """Deleting artifacts (an image's history trimmed): the rows go, each file goes once no artifact names it, and
    only the space's own; nothing changes while the output folder cannot be reached."""
    import pytest

    from app import artifacts, db
    from app.config import MARKER, OutputAway, Settings
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    out = tmp_path / "out"
    (out / ".artifacts" / "j1").mkdir(parents=True)
    f = out / ".artifacts" / "j1" / "a.png"
    f.write_bytes(b"a")
    g = out / ".artifacts" / "j1" / "b.png"
    g.write_bytes(b"b")
    c = db.connect()
    add = "INSERT INTO artifacts(job, kind, label, ord, path, profile) VALUES (?, 'original', 'Original', 0, ?, ?)"
    a1 = c.execute(add, ("j1", str(f), 0)).lastrowid
    a2 = c.execute(add, ("j2", str(f), 0)).lastrowid  # the same file in a later job's chain
    b1 = c.execute(add, ("j1", str(g), 0)).lastrowid
    other = c.execute(add, ("j3", str(g), 7)).lastrowid  # another space's
    c.commit()
    s = Settings(scan_dirs=[out])
    assert artifacts.delete(c, s, [a1, other], 0) == ["j1"]
    assert f.exists() and c.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0] == 3  # j2 still names it; j3 is not this space's
    assert artifacts.delete(c, s, [a2, b1], 0) == ["j1", "j2"]
    assert not f.exists() and g.exists()  # g: still j3's
    away = Settings(scan_dirs=[out], output_id="x")
    with pytest.raises(OutputAway):
        artifacts.delete(c, away, [other], 7)
    assert not (out / MARKER).exists()
