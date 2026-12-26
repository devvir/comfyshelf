"""The containers extensions bring: what the app says of them and asks (app/containers.py), and what ./shelf makes of an
extension's compose.yml (shelf: with_extensions, start_extensions), read by the real docker compose."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCKER = shutil.which("docker")
compose = pytest.mark.skipif(not DOCKER or subprocess.run([DOCKER, "compose", "version"], capture_output=True).returncode != 0, reason="needs docker compose")


@pytest.fixture
def shelf(tmp_path, monkeypatch):
    """A copy of the project where docker compose config is the real one, and everything else asked of Docker is only noted."""
    p = tmp_path / "shelf"
    p.mkdir()
    for f in ("shelf", ".env.example", "docker-compose.yml", "compose.desktop.yml", "compose.dev.yml", "Dockerfile"):
        shutil.copy(ROOT / f, p / f)
    for d in ("engine", "extensions"):
        shutil.copytree(ROOT / d, p / d, ignore=shutil.ignore_patterns("node_modules", "service", "web"))
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "docker").write_text(f"""#!/bin/sh
for a; do [ "$1" = compose ] && [ "$a" = config ] && exec {DOCKER} "$@"; done
echo "$*" >> {tmp_path}/asked
[ "$1" = info ] && [ -f {tmp_path}/desktop ] && echo "Docker Desktop"
[ "$1" = ps ] && echo "id-of-$(echo "$*" | sed 's/.*service=//')"
case "$*" in *cannotbuild*) [ "$2" = up ] && exit 1 ;; esac
exit 0
""")
    (bin_ / "docker").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_}:{os.environ['PATH']}")
    monkeypatch.setenv("SHELF_HOST_OS", "linux")
    monkeypatch.setenv("SYS_ROOT", str(tmp_path / "sys"))

    class It:
        dir, data = p, p / ".shelf" / "app"

        @staticmethod
        def go(*args):
            (tmp_path / "asked").write_text("")
            out = subprocess.run(["sh", "shelf", *args], cwd=p, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
            assert out.returncode == 0, out.stdout + out.stderr
            return out.stdout + out.stderr

        @staticmethod
        def asked():
            return (tmp_path / "asked").read_text().splitlines()

        @staticmethod
        def put(id, text, port=None):
            d = p / ".shelf" / "app" / "modules" / id
            d.mkdir(parents=True, exist_ok=True)
            (d / "manifest.json").write_text(json.dumps({"id": id, **({"port": port} if port else {})}))
            (d / "compose.yml").write_text(text)

        @staticmethod
        def told():
            return json.loads((p / ".shelf" / "app" / "containers.json").read_text())

        @staticmethod
        def config():
            return json.loads(subprocess.run([DOCKER, "compose", "config", "--format", "json"], cwd=p, check=True, capture_output=True, text=True).stdout)["services"]

        @staticmethod
        def desktop():
            (tmp_path / "desktop").touch()
    return It


@compose
def test_an_extensions_containers_run_beside_ours_started_after_them(shelf):
    shelf.go("-d")
    ups = [x for x in shelf.asked() if x.startswith("compose up")]
    assert ups[0].startswith("compose up -d --build --remove-orphans ") and "editor" not in ups[0] and {"engine", "api", "builder", "web"} <= set(ups[0].split())
    assert ups[1:] == ["compose up -d --build editor"]
    editor = shelf.config()["editor"]
    assert editor["network_mode"] == "host" and editor["environment"]["REEL_PORT"] == "8867" and editor["environment"]["REEL_TOKEN"]
    at = {v["target"]: v["source"] for v in editor["volumes"]}
    assert at["/data"] == str(shelf.dir / ".shelf/editor") and at["/media/output"] == str(shelf.dir / "output") and at["/media/drive"] == str(shelf.dir / ".shelf/no-output")
    assert editor["build"]["context"] == str(shelf.dir / "extensions/editor/service")
    assert shelf.told() == {"editor": {"port": 8867}}


@compose
def test_on_docker_desktop_they_are_in_the_shared_network(shelf):
    shelf.desktop()
    shelf.go("-d")
    assert shelf.config()["editor"]["network_mode"] == "service:net"


@compose
def test_one_installed_gets_its_folder_a_free_port_and_ours_untouched(shelf):
    shelf.put("talk", """services:
  talk:
    build: .
    network_mode: ${SHELF_NETWORK}
    environment: { PORT: "${TALK_PORT}" }
    volumes: ["${SHELF_DATA}/.shelf/talk:/data", "./words:/words:ro"]
  talk-db:
    image: busybox
""", port=8288)  # the engine's
    before = (ROOT / "docker-compose.yml").read_text()
    shelf.go("-d")
    port = shelf.told()["talk"]["port"]
    assert port != 8288 and shelf.config()["talk"]["environment"]["PORT"] == str(port) and (shelf.dir / ".shelf/talk").is_dir()
    assert "compose up -d --build talk talk-db" in shelf.asked() and (shelf.dir / "docker-compose.yml").read_text() == before
    assert {"talk", "talk-db", "editor", "engine", "api"} <= set(shelf.config())
    shelf.go("extensions")
    assert shelf.told()["talk"]["port"] == port  # the same from then on
    # switched off, or removed: its containers go, and nothing else's
    (shelf.data / "extensions.off").write_text("talk\n")
    shelf.go("extensions")
    assert "talk" not in shelf.told() and "talk" not in shelf.config()
    assert [x for x in shelf.asked() if x.startswith("rm ")] == ["rm -f id-of-talk", "rm -f id-of-talk-db"]
    shutil.rmtree(shelf.data / "modules/talk")
    shelf.go("extensions")
    assert not [x for x in shelf.asked() if x.startswith("rm ")]


@compose
@pytest.mark.parametrize(("text", "why"), [
    ("services:\n  api:\n    image: x\n", "must be named bad"),
    ("services:\n  bad:\n    image: x\n    privileged: true\n", "control of the whole machine"),
    ("services:\n  bad:\n    image: x\n    pid: host\n", "control of the whole machine"),
    ("services:\n  bad:\n    image: x\n    cap_add: [SYS_ADMIN]\n", "control of the whole machine"),
    ("services:\n  bad:\n    image: x\n    volumes: ['/var/run/docker.sock:/s']\n", "control of the whole machine"),
    ("services:\n  bad:\n    image: x\n    volumes: ['/etc:/etc']\n", "outside its own folders"),
    ("services:\n  bad:\n    image: x\n    volumes: ['../..:/all']\n", "outside its own folders"),
    ("services:\n  bad:\n    image: x\n    volumes: ['${SHELF_DATA}/.shelf/app:/all']\n", "outside its own folders"),
    ("services:\n  bad:\n    build: ../..\n", "outside its own folders"),
    ("services:\n  bad:\n    image: x\n    volumes: [disk:/v]\nvolumes:\n  disk:\n    driver_opts: { type: none, o: bind, device: /etc }\n", "outside its own folders"),
    ("services: [\n", "cannot be read"),
    ("services:\n  bad:\n    image: ${NOT_SET:?a value is missing}\n", "a value is missing"),
])
def test_one_that_asks_for_more_than_an_extension_has_is_left_out_and_the_rest_runs(shelf, text, why):
    shelf.put("bad", text)
    said = shelf.go("-d")
    assert "The containers of the extension bad are left out." in said and why in shelf.told()["bad"]["error"]
    assert shelf.told()["editor"] == {"port": 8867} and "bad" not in shelf.config()
    assert not [x for x in shelf.asked() if x.startswith("rm ")]  # (one that named itself api does not have ours taken away)


@compose
def test_one_that_does_not_build_is_said_and_the_rest_runs(shelf):
    shelf.put("cannotbuild", "services:\n  cannotbuild:\n    build: .\n")
    said = shelf.go("-d")
    assert "could not be started. The rest of ComfyShelf runs without them." in said
    assert "could not be built" in shelf.told()["cannotbuild"]["error"] and shelf.told()["editor"] == {"port": 8867}
    # what it kept, and the editor's projects, go with the data to another folder
    (shelf.dir / ".shelf/editor/projects").mkdir()
    (shelf.dir / ".shelf/editor/projects/1.json").write_text("{}")
    to = shelf.dir.parent / "elsewhere"
    shelf.go("data", str(to))
    assert (to / ".shelf/editor/projects/1.json").is_file() and not (shelf.dir / ".shelf/editor/projects").exists()
    shelf.go("extensions")
    assert {v["target"]: v["source"] for v in shelf.config()["editor"]["volumes"]}["/data"] == str(to / ".shelf/editor")


def test_the_names_kept_for_ours_are_the_same_in_both_places():
    import re

    from app.extensions.installing import OURS
    assert set(re.search(r'^RESERVED="(.*)"', (ROOT / "shelf").read_text(), re.M)[1].split()) == OURS


@pytest.fixture
def app(monkeypatch, tmp_path):
    from app import containers, context, extensions, manager
    monkeypatch.setattr(containers, "_file", lambda name: tmp_path / name)
    e = extensions.Extension("editor", "Video editor", "1", "", ROOT / "extensions/editor", True, ())
    plain = extensions.Extension("trim", "Trim", "1", "", ROOT / "extensions/trim", True, ())
    monkeypatch.setattr(extensions, "every", lambda: [e, plain])
    monkeypatch.setattr(extensions, "known", lambda: [e, plain])
    monkeypatch.delenv("EDITOR_URL", raising=False)
    builder = {"code": 409, "running": True, "asked": 0}

    def ask(method, path, body=None, timeout=10):
        builder["asked"] += path == "/extensions"
        return (builder["code"], {}) if method == "POST" else (200, {"running": builder["running"]})
    monkeypatch.setattr(manager, "_builder", ask)
    monkeypatch.setattr(containers, "_asked", False)
    monkeypatch.setattr(containers, "_working", None)
    assert context
    return containers, e, plain, builder, tmp_path / "containers.json"


def test_how_an_extensions_containers_are(app):
    containers, e, plain, _, f = app
    assert containers.state(e) == (None, None) and containers.address("editor") == "http://127.0.0.1:8867"  # ./shelf said nothing: its own port
    f.write_text('{"editor": {"port": 8901}}')
    assert containers.state(e) == ("running", None) and containers.address("editor") == "http://127.0.0.1:8901"
    assert containers.state(plain) == (None, None)
    f.write_text('{"editor": {"error": "No."}}')
    assert containers.state(e) == ("failed", "No.")
    e.on = False
    assert containers.state(e) == (None, None)


def test_a_change_is_handed_to_the_builder_when_it_is_free(app):
    containers, e, plain, builder, f = app
    f.write_text('{"editor": {"port": 8867}}')
    containers.set_up("trim")  # brings none: nothing to do
    assert not containers._asked
    containers.set_up("editor")
    assert containers._asked and containers.state(e) == ("starting", None)
    containers._round()
    assert containers._asked and builder["asked"] == 1  # a build is running: asked again later
    builder["code"] = 202
    containers._round()
    assert not containers._asked and builder["asked"] == 2 and containers.state(e)[0] == "starting"
    builder["running"] = False  # it ended, and ./shelf said nothing of it
    containers._round()
    assert containers.state(e) == ("failed", containers.FAILED) and containers._working is None
    e.on = False
    containers.set_up("editor")
    assert (f.parent / "extensions.off").read_text() == "editor\n" and containers._asked  # so they are taken away
