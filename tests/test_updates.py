"""Updating from the page (app/updates.py, the builder's /update, ./shelf update --check): what is newer is looked for
side by side, one that cannot be reached hides nothing, and the engine gets exactly the versions that were shown."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import urllib.request

import pytest

from app import manager, updates

from .test_builder_status import b  # noqa: F401 - the builder, served
from .test_shelf_token import ROOT

A, B = "a" * 40, "b" * 40


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(manager, "config_dir", lambda: tmp_path)
    (tmp_path / "comfyui.txt").write_text("v0.47.1\n")
    (tmp_path / "packs.txt").write_text(f"https://github.com/x/One {A}\nhttps://github.com/x/Two {A}\nhttps://github.com/x/Gone {A}\n")
    updates.forget()
    yield tmp_path
    updates.forget()


def _head(url, timeout=20):
    if url.endswith("Gone"):
        raise manager.ManagerError(f"{url} could not be reached.")
    return B if url.endswith("One") else A


def test_each_part_is_looked_for_on_its_own_and_kept_for_a_while(engine, monkeypatch):
    asked = []
    monkeypatch.setattr(manager, "releases", lambda: asked.append(1) or ["v0.48.0", "v0.47.1"])
    monkeypatch.setattr(manager, "head_commit", _head)
    monkeypatch.setattr(manager, "shelf_updates", lambda: (_ for _ in ()).throw(manager.ManagerError("The builder is not running.")))
    got = updates.look()
    assert got["shelf"] == {"error": "The builder is not running."}
    assert got["comfyui"] == {"now": "v0.47.1", "latest": "v0.48.0", "newer": True}
    assert [(p["dir"], p.get("latest"), bool(p.get("error"))) for p in got["packs"]] == [("One", B, False), ("Two", None, False), ("Gone", None, True)]
    updates.look()
    assert len(asked) == 1  # as found before
    updates.look(again=True)
    assert len(asked) == 2


def test_the_engine_gets_exactly_the_versions_shown_and_nothing_while_the_builder_is_busy(engine, monkeypatch):
    applied, busy = [], [True]
    monkeypatch.setattr(manager, "build_status", lambda: {"running": busy[0]})
    monkeypatch.setattr(manager, "apply", lambda: applied.append(1))
    with pytest.raises(manager.ManagerError, match="A build is running"):
        manager.update_engine("v0.48.0", {"https://github.com/x/One": B})
    assert manager.read_version() == "v0.47.1" and not applied  # nothing set
    busy[0] = False
    with pytest.raises(manager.ManagerError, match="not in the engine"):
        manager.update_engine(None, {"https://github.com/x/Other": B})
    manager.update_engine("v0.48.0", {"https://github.com/x/One": B})
    assert manager.read_version() == "v0.48.0" and applied == [1]
    assert {p.dir: p.commit for p in manager.read_packs()[1]} == {"One": B, "Two": A, "Gone": A}


def test_the_builder_reads_what_the_launcher_found(b, monkeypatch):  # noqa: F811
    said = {"out": "at 0df8604 2026-12-25\nbehind 2\nnew Second: more\nnew First\n", "err": "", "code": 0}
    monkeypatch.setattr(b, "on_host", lambda *a, **k: ["sh", "-c", 'printf "%s" "$1"; printf "%s" "$2" >&2; exit "$3"', "sh", said["out"], said["err"], str(said["code"])])
    assert b.update_state() == {"at": "0df8604", "date": "2026-12-25", "behind": 2, "changes": ["Second: more", "First"]}
    said.update(out="", err="The ComfyShelf updates could not be reached.\n", code=1)
    assert b.update_state() == {"error": "The ComfyShelf updates could not be reached."}
    with pytest.raises(urllib.error.HTTPError):  # asked with the key only
        urllib.request.urlopen(f"{b.url}/update")


def test_the_launcher_says_how_far_behind_a_clone_is(tmp_path, monkeypatch):
    git = lambda *a, cwd: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True)  # noqa: E731
    src, here = tmp_path / "src", tmp_path / "here"
    src.mkdir()
    git("init", "-q", "-b", "main", cwd=src)
    (src / "shelf").write_text((ROOT / "shelf").read_text())
    git("add", ".", cwd=src)
    git("commit", "-qm", "One", cwd=src)
    git("clone", "-q", str(src), str(here), cwd=tmp_path)
    check = lambda: subprocess.run(["sh", "./shelf", "update", "--check"], cwd=here, capture_output=True, text=True, stdin=subprocess.DEVNULL)  # noqa: E731
    p = check()
    assert p.returncode == 0 and re.fullmatch(r"at [0-9a-f]{7,} \d{4}-\d\d-\d\d\nbehind 0\n", p.stdout), p.stderr
    for m in ("Two: a fix", "Three"):
        git("commit", "-q", "--allow-empty", "-m", m, cwd=src)
    assert check().stdout.splitlines()[1:] == ["behind 2", "new Three", "new Two: a fix"]
    # what git says is passed on, and not only that it failed
    git("remote", "set-url", "origin", str(tmp_path / "nowhere"), cwd=here)
    p = check()
    assert p.returncode and "The ComfyShelf updates could not be reached. Git says: " in p.stderr and "nowhere" in p.stderr
    # cloned from GitHub over SSH, whose key only a terminal can open: read over HTTPS
    git("remote", "set-url", "origin", "git@github.com:devvir/comfyshelf", cwd=here)
    (tmp_path / "bin").mkdir()
    fake = tmp_path / "bin" / "git"
    fake.write_text(f"""#!/bin/sh
case "$*" in
  *insteadOf*fetch*) echo "$*" > {tmp_path}/asked ;;
  fetch*) echo "git@github.com: Permission denied (publickey)." >&2; exit 128 ;;
  *) exec {shutil.which("git")} "$@" ;;
esac
""")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    assert check().returncode == 0 and "url.https://github.com/.insteadOf=git@github.com:" in (tmp_path / "asked").read_text()
    git("checkout", "-q", "--detach", cwd=here)
    p = check()
    assert p.returncode and "not on a branch that gets updates" in p.stderr


def test_the_launcher_run_by_the_page_is_on_the_machines_own_network(b):  # noqa: F811
    """Where names are looked up as the machine does: on a network of Docker's, most Linux systems' own service for it is
    not there, and git reached nothing."""
    cmd = b.on_host("update", "--check")
    assert cmd[:2] == ["docker", "run"] and cmd[cmd.index("--network") + 1] == "host"


def test_the_helper_on_docker_desktop_runs_every_command_the_builder_asks_for():
    asked = set(re.findall(r'on_host\("([a-z]+)"', (ROOT / "builder/builder.py").read_text()))
    allowed = set(re.findall(r'"([a-z]+)"', re.search(r"^ALLOWED = \{(.*?)\}", (ROOT / "agent/agent.py").read_text(), re.M)[1]))
    assert {"folder", "output", "update"} <= asked and asked <= allowed
