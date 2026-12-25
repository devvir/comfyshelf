"""An output folder on another drive (./shelf output): new files wait in the local staging folder while the drive is
away, a scan then leaves its files alone, nothing that would change them runs, and the library's paths follow the
folder when it moves (config.py, jobs.py, trash.py, reindex.py)."""
import os
import time
from pathlib import Path

import pytest

from app import db, jobs, reindex, scanner
from app.config import MARKER, OutputAway, Settings
from tests.samples import graph, write_png

QUIET = lambda *_: None  # noqa: E731


@pytest.fixture
def place(tmp_path):
    """A drive's output folder (marked), and the shelf folder's own staging folder beside it."""
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    out, local = tmp_path / "drive" / "comfyshelf", tmp_path / "shelf" / "output"
    out.mkdir(parents=True)
    (out / MARKER).write_text("abc123\n")
    s = Settings(scan_dirs=[out], staging=local / ".staging", output_id="abc123")
    return s, out, local / ".staging"


def _old(p: Path) -> Path:
    t = time.time() - 3600
    os.utime(p, (t, t))
    return p


def _away(out: Path) -> None:
    (out / MARKER).unlink()


def test_the_output_folder_is_reachable_only_with_its_marker(place, tmp_path):
    s, out, _ = place
    assert s.output_ready()
    (out / MARKER).write_text("another\n")  # another folder's marker: not this one
    assert not s.output_ready()
    _away(out)
    assert not s.output_ready()
    with pytest.raises(OutputAway):
        s.need_output()
    assert Settings(scan_dirs=[tmp_path]).output_ready()  # inside the shelf folder: always there


def test_while_the_drive_is_away_new_files_wait_in_the_staging_folder_and_are_filed_when_it_is_back(place):
    s, out, staging = place
    _away(out)
    f = _old(write_png(staging / "cs-a~12345678_00001_.png", graph(seed=5)))
    r = jobs._run("watch", s)
    assert r["move"] is None and f.exists()  # indexed where it waits, not moved
    c = db.connect()
    assert c.execute("SELECT path FROM images").fetchone()[0] == str(f)
    assert jobs.scan_roots(s) == [staging]  # a full scan leaves the drive's files alone, and still sees the waiting ones
    (out / MARKER).write_text("abc123\n")
    jobs._run("watch", s)
    path = c.execute("SELECT path FROM images").fetchone()[0]
    assert not f.exists() and path.startswith(str(out) + "/") and Path(path).exists()  # filed onto the drive


def test_a_full_scan_with_the_drive_away_takes_nothing_on_it_for_deleted(place):
    s, out, staging = place
    staging.mkdir(parents=True)
    _old(write_png(out / "images" / "a.png", graph(seed=1)))
    scanner.scan(jobs.scan_roots(s), [], log=QUIET)
    _away(out)
    (out / "images" / "a.png").rename(out / "a.png.elsewhere")  # (the drive gone: its files are not there either)
    st = scanner.scan(jobs.scan_roots(s), [], log=QUIET)
    assert st["missing"] == 0
    assert db.connect().execute("SELECT missing FROM images").fetchone()[0] == 0


def test_the_trash_changes_nothing_while_the_drive_is_away(place):
    from app import trash
    s, out, _ = place
    _old(write_png(out / "images" / "a.png", graph(seed=1)))
    scanner.scan([out], [], log=QUIET)
    c = db.connect()
    iid, sha = c.execute("SELECT id, sha256 FROM images").fetchone()
    _away(out)
    for go in (lambda: trash.delete(c, s, 0, [(iid, sha)]), lambda: trash.restore(c, s, 0, None), lambda: trash.destroy(c, s, 0, None)):
        with pytest.raises(OutputAway):
            go()
    assert c.execute("SELECT COUNT(*) FROM images").fetchone()[0] == 1  # not taken for gone


def test_the_paths_follow_the_output_folder_but_never_the_staging_folder_and_wait_for_the_drive(place, tmp_path):
    s, out, staging = place
    a = _old(write_png(out / "images" / "a.png", graph(seed=1)))
    w = _old(write_png(staging / "w.png", graph(seed=2)))
    scanner.scan([out, staging], [], log=QUIET)
    reindex.relocate(out, log=QUIET, staging=staging)
    new = tmp_path / "other" / "comfyshelf"
    new.parent.mkdir()
    assert reindex.relocate(new, log=QUIET, staging=staging, ready=False) == 0  # the drive is away: later
    out.rename(new)
    assert reindex.relocate(new, log=QUIET, staging=staging) == 1
    paths = {r[0] for r in db.connect().execute("SELECT path FROM images")}
    assert paths == {str(new / "images" / "a.png"), str(w)} and not a.exists()


def test_the_page_is_told_where_the_output_folder_is_whether_it_is_there_and_what_waits(place, monkeypatch):
    from app import context, output_folder
    s, out, staging = place
    monkeypatch.setattr(context, "settings", s)
    s.output_host = "/mnt/sata/comfyshelf"  # (set from the terminal: the setting takes it, and nothing moves back)
    _away(out)
    _old(write_png(staging / "cs-a~12345678_00001_.png", graph(seed=5)))
    jobs._run("watch", s)
    st = output_folder.state(db.connect())
    assert st == {"folder": "/mnt/sata/comfyshelf", "reachable": False, "waiting": 1, "setting": None, "error": None}


def test_a_new_output_folder_in_settings_is_asked_of_the_builder_and_a_failure_is_shown(place, monkeypatch):
    from app import context, host_setting, manager, output_folder, prefs
    s, *_ = place
    monkeypatch.setattr(context, "settings", s)
    s.output_host = ""
    asked: list = []
    monkeypatch.setattr(manager, "output_folder", asked.append)
    monkeypatch.setattr(manager, "follow", lambda: None)
    monkeypatch.setattr(manager, "build_status", lambda: {"task": "output", "running": False, "ok": False,
                                                          "log": ["ComfyShelf cannot write to /mnt/sata. Give your user write access to the folder, then try again."]})
    monkeypatch.setattr(output_folder, "setting", host_setting.HostSetting("output", output_folder._ask, lambda *a: None, "output.changed",
                                                                           output_folder.setting.failed_text))
    assert output_folder.wanted() is None
    prefs.put("library.output.folder", "/mnt/sata/")
    assert output_folder.wanted() == ("/mnt/sata",)  # (the page's change is not taken for the terminal's)
    assert output_folder.wanted() == ("/mnt/sata",)
    output_folder.work()
    output_folder.work()
    assert asked == ["/mnt/sata"]
    st = output_folder.state(db.connect())
    assert st["setting"] == "/mnt/sata" and st["error"].startswith("ComfyShelf cannot write to /mnt/sata.")
    s.output_host = "/mnt/sata"  # (applied: the API started again with it)
    assert output_folder.wanted() is None and output_folder.state(db.connect())["error"] is None
    prefs.put("library.output.folder", "")
    s.output_host = "/mnt/other"  # set from the terminal meanwhile: the setting follows it
    assert output_folder.wanted() is None and prefs.now().library.output.folder == "/mnt/other"
