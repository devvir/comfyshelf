"""./shelf finds the machine's GPU and builds the engine for it: a made-up /sys (SYS_ROOT) and a stand-in
docker, in a copy of the project."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
API_PYTHON = (ROOT / "Dockerfile").read_text().split("\n", 1)[0].removeprefix("FROM ").split()[0]  # the engine's base without a GPU


@pytest.fixture(autouse=True)
def on_linux(monkeypatch):
    """Every test is of a Linux machine unless it says otherwise (SHELF_HOST_OS), wherever the tests run: CI runs
    them on a Mac too, for ./shelf's commands there."""
    monkeypatch.setenv("SHELF_HOST_OS", "linux")


@pytest.fixture
def project(tmp_path):
    p = tmp_path / "shelf"
    p.mkdir()
    for f in ("shelf", ".env.example", "docker-compose.yml", "Dockerfile"):
        shutil.copy(ROOT / f, p / f)
    shutil.copytree(ROOT / "engine", p / "engine")
    models = tmp_path / "models"
    models.mkdir()
    env = (ROOT / ".env.example").read_text().replace("MODELS_DIR=", f"MODELS_DIR={models}")
    (p / ".env").write_text(env)
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "docker").write_text('#!/bin/sh\n[ "$1" = info ] && [ -n "$NVIDIA_DOCKER" ] && echo " Runtimes: io.containerd.runc.v2 nvidia runc"\nexit 0\n')
    (bin_ / "docker").chmod(0o755)
    return p, tmp_path / "sys", f"{bin_}:{os.environ['PATH']}"


def gpu(sys: Path, card: str, vendor: str, device: str):
    d = sys / "class" / "drm" / card / "device"
    d.mkdir(parents=True)
    (d / "vendor").write_text(vendor + "\n")
    (d / "device").write_text(device + "\n")
    (sys / "class" / "drm" / f"{card}-HDMI-A-1").mkdir()  # a connector, not a device
    (d / "drm" / card).mkdir(parents=True)  # the card's device files, as the kernel lists them
    (d / "drm" / f"renderD{128 + int(card[4:])}").mkdir()


def run(project, **env):
    p, sys, path = project
    out = subprocess.run(["sh", "shelf", "hardware"], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys), **env},
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    vals = dict(line.split("=", 1) for line in (p / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
    return out.stdout + out.stderr, vals, (p / "compose.hardware.yml").read_text()


def test_no_gpu_runs_on_the_cpu(project):
    (project[1] / "class" / "drm").mkdir(parents=True)
    said, env, compose = run(project)
    assert (env["HW_USED"], env["TORCH"], env["HW_ARGS"], env["ENGINE_BASE"]) == ("cpu", "cpu", "--cpu", API_PYTHON)
    assert "--cpu" not in env["COMFY_ARGS"] and env["COMPOSE_FILE"] == "docker-compose.yml:compose.hardware.yml:compose.extensions.yml"
    assert "engine:\n    {}" in compose and "the CPU" in said


def test_a_base_updated_in_the_code_reaches_a_machine_set_up_before(project):
    """The hardware is looked at again only when it changes, but the base image is the code's on every run."""
    (project[1] / "class" / "drm").mkdir(parents=True)
    run(project)
    env_file = project[0] / ".env"
    env_file.write_text(env_file.read_text().replace(f"ENGINE_BASE={API_PYTHON}", "ENGINE_BASE=python:3.12.0-slim"))
    said, env, _ = run(project)
    assert env["ENGINE_BASE"] == API_PYTHON and "Looking at this machine's hardware" not in said


def test_a_machine_set_up_before_the_side_engines_gets_them(project):
    """What ./shelf writes for the engines changed (LAYOUT): a machine set up with an older ./shelf gets it written
    again on its next run, though its hardware is the same."""
    gpu(project[1], "card0", "0x8086", "0xe223")
    run(project)
    env_file = project[0] / ".env"
    old = env_file.read_text()
    env_file.write_text(old.replace("HW_SEEN=layout=2 side= ", "HW_SEEN="))  # as an older ./shelf wrote it
    (project[0] / "compose.hardware.yml").write_text("services:\n  engine:\n    devices: [/dev/dri:/dev/dri]\n")
    said, env, compose = run(project)
    assert "Looking at this machine's hardware" in said and "side-1-1:" in compose and env["SIDE_URLS"]
    again, _, _ = run(project)
    assert "Looking" not in again  # once


def test_one_intel_arc_card_is_one_engine_that_sees_it(project):
    gpu(project[1], "card0", "0x8086", "0xe223")
    said, env, compose = run(project)
    assert (env["HW_USED"], env["TORCH"], env["HW_ARGS"]) == ("intel", "xpu", "")
    assert env["ENGINE_BASE"].startswith("intel/compute-runtime:") and "/dev/dri:/dev/dri" in compose and "engine-2" not in compose
    assert "Intel GPU" in said
    again, _, _ = run(project)  # nothing changed: nothing to say
    assert "Looking" not in again


def _services(compose: str) -> dict[str, list[str]]:
    """The file ./shelf wrote, as each service's lines."""
    out: dict[str, list[str]] = {}
    for line in compose.splitlines():
        if line.startswith("  ") and not line.startswith("   "):
            out[line.strip().rstrip(":")] = []
        elif line.startswith("    "):
            out[list(out)[-1]].append(line.strip())
    return out


def test_two_intel_arc_cards_get_an_engine_each_that_sees_only_its_card(project):
    p, sys, _ = project
    gpu(sys, "card0", "0x8086", "0xe223")
    gpu(sys, "card1", "0x8086", "0xe223")
    said, env, compose = run(project)
    assert (env["HW_USED"], env["TORCH"]) == ("intel", "xpu")
    made = _services(compose)
    sides = [f"side-{i}-{j}" for j in range(1, 17) for i in (1, 2)]
    assert list(made) == ["engine", "engine-2", "engine-all", "api", *sides]
    # up to sixteen small engines beside each card's, for Counts: on that card only, started by the app as its setting says
    assert made["side-1-1"][:4] == ["extends: { file: docker-compose.yml, service: engine }", "container_name: comfyshelf-side-1-1", "profiles: [side]",
                                    'environment: { PORT: "8292", OMP_NUM_THREADS: "1", MKL_NUM_THREADS: "1", OPENBLAS_NUM_THREADS: "1" }']  # one processor thread each
    assert all("devices: [/dev/dri/renderD128:/dev/dri/renderD128, /dev/dri/card0:/dev/dri/card0]" in made[f"side-1-{j}"] for j in range(1, 17))
    assert all("devices: [/dev/dri/renderD129:/dev/dri/renderD129, /dev/dri/card1:/dev/dri/card1]" in made[f"side-2-{j}"] for j in range(1, 9))
    assert env["SIDE_URLS"].split(",")[:3] == ["side-1-1=http://127.0.0.1:8292", "side-2-1=http://127.0.0.1:8293", "side-1-2=http://127.0.0.1:8294"]
    assert "devices: [/dev/dri/renderD128:/dev/dri/renderD128, /dev/dri/card0:/dev/dri/card0]" in made["engine"]
    assert "devices: [/dev/dri/renderD129:/dev/dri/renderD129, /dev/dri/card1:/dev/dri/card1]" in made["engine-2"]
    assert not any("/dev/dri:/dev/dri" in x for x in made["engine"] + made["engine-2"])  # neither sees the whole folder
    assert made["engine-2"][:3] == ["extends: { file: docker-compose.yml, service: engine }", "container_name: comfyshelf-engine-2", 'environment: { PORT: "8289" }']
    # one more engine that sees every card, for a job given all of them (Speed): not started with the others
    assert made["engine-all"][:5] == ["extends: { file: docker-compose.yml, service: engine }", "container_name: comfyshelf-engine-all", "profiles: [speed]",
                                      'environment: { PORT: "8291" }',  # (8290 is HADM's)
                                      "devices: [/dev/dri/renderD128:/dev/dri/renderD128, /dev/dri/card0:/dev/dri/card0, /dev/dri/renderD129:/dev/dri/renderD129, /dev/dri/card1:/dev/dri/card1]"]
    assert made["api"] == ['environment: { ENGINE_URLS: "http://127.0.0.1:8288,http://127.0.0.1:8289", ENGINE_ALL_URL: "http://127.0.0.1:8291", ENGINE_CARDS: "card0,card1" }']
    assert "Card 1 (card0): has an engine." in said and "Card 2 (card1): has an engine." in said and "./shelf cards 1 2" in said

    def cards(*args):
        out = subprocess.run(["sh", "shelf", "cards", *args], cwd=p, env={**os.environ, "PATH": project[2], "SYS_ROOT": str(sys)},
                             capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        return out.returncode, out.stdout + out.stderr, (p / "compose.hardware.yml").read_text()
    assert cards("--list")[1].split("\n")[:2] == ["1 used card0", "2 used card1"]
    # after a restart of the machine the kernel numbered the cards' render files the other way round (two cards of one
    # kind, found in another order): the engines are given each card's own files again, not the ones written before
    for card, render in (("card0", "renderD129"), ("card1", "renderD128")):
        d = sys / "class" / "drm" / card / "device" / "drm"
        next(x for x in d.iterdir() if x.name.startswith("renderD")).rename(d / render)
    code, said, compose = cards()
    made = _services(compose)
    assert "devices: [/dev/dri/renderD129:/dev/dri/renderD129, /dev/dri/card0:/dev/dri/card0]" in made["engine"]
    assert "devices: [/dev/dri/renderD128:/dev/dri/renderD128, /dev/dri/card1:/dev/dri/card1]" in made["engine-2"]
    for card, render in (("card0", "renderD128"), ("card1", "renderD129")):  # (and as it was, for what follows)
        d = sys / "class" / "drm" / card / "device" / "drm"
        next(x for x in d.iterdir() if x.name.startswith("renderD")).rename(d / render)
    cards()
    # root keeps a card for something else: one engine, which sees the card chosen and not the other
    code, said, compose = cards("2")
    made = _services(compose)
    assert code == 0 and [m for m in made if not m.startswith("side-")] == ["engine"] and "Looking at this machine's hardware" in said  # looked at again: the choice changed
    assert "devices: [/dev/dri/renderD129:/dev/dri/renderD129, /dev/dri/card1:/dev/dri/card1]" in made["engine"] and "card0" not in compose
    assert cards("--list")[1].split("\n")[:2] == ["1 unused card0", "2 used card1"]
    assert "Card 1 (card0): not used." in cards()[1]
    code, said, compose = cards("3")
    assert code != 0 and "There is no card 3." in said and "card0" not in compose  # refused: nothing changed
    assert cards("x")[0] != 0
    code, _, compose = cards("all")
    assert code == 0 and "engine-2" in compose and cards("--list")[1].startswith("1 used card0\n2 used card1")


def test_an_integrated_gpu_beside_arc_cards_gets_no_engine(project):
    """A Core Ultra's own graphics and two Arc cards: the cards get the engines."""
    sys = project[1]
    gpu(sys, "card0", "0x8086", "0x7d55")  # integrated
    gpu(sys, "card1", "0x8086", "0xe223")
    gpu(sys, "card2", "0x8086", "0xe223")
    made = _services(run(project)[2])
    assert [m for m in made if not m.startswith("side-")] == ["engine", "engine-2", "engine-all", "api"]
    assert "card0" not in "".join(x for m in made if m.startswith("side-") for x in made[m])
    assert "/dev/dri/card1:/dev/dri/card1" in made["engine"][0] and "/dev/dri/card2:/dev/dri/card2" in made["engine-2"][3]
    assert "card0" not in "".join(made["engine"] + made["engine-2"] + made["engine-all"])  # the engine for every card sees the cards, not the integrated GPU


def test_an_integrated_gpu_alone_is_the_one_engine(project):
    gpu(project[1], "card0", "0x8086", "0x7d55")
    _, env, compose = run(project)
    assert env["HW_USED"] == "intel" and "/dev/dri:/dev/dri" in compose and "engine-2" not in compose


def test_two_nvidia_cards_get_an_engine_each_by_number(project, tmp_path):
    made = _services(run(project, **_nvidia(project, tmp_path, "595.45.04", "NVIDIA GeForce RTX 4070"))[2])
    assert [m for m in made if not m.startswith("side-")] == ["engine"] and "count: all" in made["engine"][0]  # one card: every card, as ever
    gpu(project[1], "card1", "0x10de", "0x2684")
    made = _services(run(project, **_nvidia(project, tmp_path, "595.45.04", "NVIDIA GeForce RTX 4070"))[2])
    assert [m for m in made if not m.startswith("side-")] == ["engine", "engine-2", "engine-all", "api"]
    assert 'device_ids: ["0"]' in made["engine"][0] and 'device_ids: ["1"]' in made["engine-2"][3] and 'device_ids: ["0", "1"]' in made["engine-all"][4]
    # the second card alone: the one engine is given that card by its own number
    (project[0] / ".shelf" / "engine").mkdir(parents=True, exist_ok=True)
    (project[0] / ".shelf" / "engine" / "cards").write_text("2\n")
    made = _services(run(project, **_nvidia(project, tmp_path, "595.45.04", "NVIDIA GeForce RTX 4070"))[2])
    assert [m for m in made if not m.startswith("side-")] == ["engine"] and 'device_ids: ["1"]' in made["engine"][0]
    assert 'device_ids: ["1"]' in made["side-1-1"][-1]  # the side engines are on that card too


def test_an_old_intel_igpu_or_nvidia_without_dockers_toolkit_is_the_cpu(project):
    gpu(project[1], "card0", "0x8086", "0x9a49")  # Iris Xe (11th gen): no PyTorch for it
    assert run(project)[1]["HW_USED"] == "cpu"
    gpu(project[1], "card1", "0x10de", "0x2684")  # a new card: looked at again
    said, env, _ = run(project)
    assert env["HW_USED"] == "cpu" and "NVIDIA Container Toolkit" in said
    said, env, compose = run(project, NVIDIA_DOCKER="1")
    assert (env["HW_USED"], env["TORCH"]) == ("nvidia", "cu128") and "driver: nvidia" in compose
    assert "could not be read" in said  # no driver to ask: the build that runs on every card


def _nvidia(project, tmp_path, driver: str, card: str = ""):
    if not (project[1] / "class" / "drm" / "card0").exists():
        gpu(project[1], "card0", "0x10de", "0x2684")
    proc = tmp_path / "proc" / "driver" / "nvidia"
    (proc / "gpus" / "0000:01:00.0").mkdir(parents=True, exist_ok=True)
    (proc / "version").write_text(f"NVRM version: NVIDIA UNIX Open Kernel Module for x86_64  {driver}  Release Build\nGCC version:  gcc version 13.3.0\n")
    (proc / "gpus" / "0000:01:00.0" / "information").write_text(f"Model: \t\t {card}\nIRQ:   \t\t 150\n" if card else "IRQ: 1\n")
    return {"NVIDIA_DOCKER": "1", "PROC_ROOT": str(tmp_path / "proc")}


@pytest.mark.parametrize("driver, card, torch", [
    ("595.45.04", "NVIDIA GeForce RTX 4070", "cu132"),   # this driver only works with the newer cards
    ("590.44.01", "", "cu132"),
    ("580.65.06", "NVIDIA GeForce RTX 3060", "cu132"),   # the card's name settles it
    ("580.65.06", "NVIDIA GeForce GTX 1080 Ti", "cu128"),
    ("580.126.20", "Tesla V100-PCIE-16GB", "cu128"),
    ("580.65.06", "NVIDIA Something New", "cu128"),      # not known, nobody to ask: the build that runs on every card
    ("570.144", "NVIDIA GeForce RTX 3060", "cu128"),     # the newer build needs driver 580
])
def test_nvidia_gets_the_pytorch_build_its_driver_and_card_can_run(project, tmp_path, driver, card, torch):
    said, env, _ = run(project, **_nvidia(project, tmp_path, driver, card))
    assert (env["HW_USED"], env["TORCH"]) == ("nvidia", torch), said
    if card == "NVIDIA Something New":
        assert "could not tell" in said and "NVIDIA_BUILD=cu132" in said
    if driver.startswith("570"):
        assert "needs driver 580" in said


def test_nvidia_build_set_in_env_is_kept_and_a_new_driver_is_looked_at_again(project, tmp_path):
    extra = _nvidia(project, tmp_path, "580.65.06", "NVIDIA GeForce GTX 1080")
    assert run(project, **extra)[1]["TORCH"] == "cu128"
    again, env, _ = run(project, **extra)
    assert "Looking" not in again and env["TORCH"] == "cu128"  # nothing changed
    p = project[0]
    (p / ".env").write_text((p / ".env").read_text().replace("NVIDIA_BUILD=\n", "NVIDIA_BUILD=cu132\n"))
    assert run(project, **extra)[1]["TORCH"] == "cu132"  # your word over what was found
    (p / ".env").write_text((p / ".env").read_text().replace("NVIDIA_BUILD=cu132\n", "NVIDIA_BUILD=\n"))
    assert run(project, **_nvidia(project, tmp_path, "595.45.04", "NVIDIA GeForce RTX 4070"))[1]["TORCH"] == "cu132"


def test_a_hardware_set_in_env_is_kept(project):
    p = project[0]
    (p / ".env").write_text((p / ".env").read_text().replace("HARDWARE=auto", "HARDWARE=cpu"))
    gpu(project[1], "card0", "0x8086", "0xe223")
    assert run(project)[1]["HW_USED"] == "cpu"


def comfyui(root: Path) -> Path:
    """A ComfyUI install: models, images, a workflow, an input, a node pack (a git clone)."""
    c = root / "ComfyUI"
    for d in ("comfy", "custom_nodes", "models/checkpoints", "models/loras", "output/2026-12-01", "user/default/workflows", "input"):
        (c / d).mkdir(parents=True)
    (c / "main.py").write_text("")
    (c / "models/checkpoints/big.safetensors").write_bytes(b"x" * 1000)
    (c / "models/loras/style.safetensors").write_bytes(b"y" * 100)
    (c / "output/2026-12-01/ComfyUI_00001_.png").write_bytes(b"png")
    (c / "user/default/workflows/mine.json").write_text("{}")
    (c / "input/face.png").write_bytes(b"in")
    pack = c / "custom_nodes" / "Some-Pack"
    subprocess.run(["git", "init", "-q", str(pack)], check=True)
    subprocess.run(["git", "-C", str(pack), "remote", "add", "origin", "https://github.com/someone/Some-Pack.git"], check=True)
    subprocess.run(["git", "-C", str(pack), "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "--allow-empty", "-m", "i"], check=True)
    return c


def run_import(project, cui, **env):
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    out = subprocess.run(["sh", "shelf", "import", str(cui)], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys), **env},
                         capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    assert out.returncode == 0, out.stdout + out.stderr
    vals = dict(line.split("=", 1) for line in (p / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
    return out.stdout + out.stderr, vals


def test_a_comfyui_brought_in_on_the_same_disk_is_linked(project, tmp_path):
    cui = comfyui(tmp_path)
    said, env = run_import(project, cui)
    data = project[0]   # everything in the shelf's folder, as in ComfyUI
    model = data / "models/checkpoints/big.safetensors"
    assert model.stat().st_ino == (cui / "models/checkpoints/big.safetensors").stat().st_ino and "MODELS_DIR" not in env
    assert (data / "output/2026-12-01/ComfyUI_00001_.png").exists()
    assert (data / "user/default/workflows/mine.json").exists() and (data / "input/face.png").exists()
    packs = (data / ".shelf/engine/packs.txt").read_text()
    assert "https://github.com/someone/Some-Pack " in packs and "2 linked" in said
    shutil.rmtree(cui)  # ComfyUI gone: ComfyShelf has all it needs
    assert model.read_bytes() == b"x" * 1000


def test_on_another_disk_it_copies(project, tmp_path):
    cui = comfyui(tmp_path)
    said, env = run_import(project, cui, SHELF_NO_LINKS="1")
    copy = project[0] / "models/loras/style.safetensors"
    assert copy.read_bytes() == b"y" * 100 and copy.stat().st_ino != (cui / "models/loras/style.safetensors").stat().st_ino
    assert "another disk" in said and "1 copied" in said


def check(project, folder, **env):
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    out = subprocess.run(["sh", "shelf", "import", "--check", str(folder)], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys), **env},
                         capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    assert out.returncode == 0, out.stdout + out.stderr
    return dict(line.split("=", 1) for line in out.stdout.splitlines())


def test_check_says_what_bringing_it_in_would_do(project, tmp_path):
    cui = comfyui(tmp_path)
    c = check(project, cui)
    assert c["comfyui"] == "yes" and c["models"] == "link" and c["models_files"] == "2" and c["images"] == "link"
    assert c["workflows"] == "1" and c["packs"] == "1" and c["free"]
    assert "done" not in c
    (project[0] / ".env").write_text((project[0] / ".env").read_text() + f"IMPORTED={cui}\n")
    assert check(project, cui)["done"] == "yes"  # brought in before: the page says so instead of offering it again
    assert check(project, cui, SHELF_NO_LINKS="1")["models"] == "copy"
    assert check(project, tmp_path / "nothing") == {"comfyui": "no"}
    data = project[0]
    assert not list(data.rglob(".shelf-link-test")) and not (data / "models/checkpoints/big.safetensors").exists()  # nothing brought in


def test_the_builder_runs_shelf_import_for_the_page(project, tmp_path, monkeypatch):
    """The Manager's Import: the builder runs ./shelf import on the machine (a stand-in docker runs what it would run
    in its container, here)."""
    import importlib.util
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    calls = tmp_path / "calls"
    (Path(path.split(":")[0]) / "docker").write_text(f'''#!/bin/sh
echo "$*" >> {calls}
case $1 in
  run) shift; while [ "$1" != /host ]; do [ "$1" = -e ] && export "$2"; shift; done; shift; exec "$@" ;;
  info) exit 0 ;;
esac
exit 0
''')
    cui = comfyui(tmp_path)
    monkeypatch.setenv("PATH", path)
    monkeypatch.setenv("SYS_ROOT", str(sys))
    monkeypatch.setenv("SHELF_NO_LINKS", "1")
    monkeypatch.setenv("ENGINE_CONFIG", str(tmp_path / "cfg"))
    monkeypatch.chdir(p)
    spec = importlib.util.spec_from_file_location("builder", ROOT / "builder" / "builder.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    b.ENV.update(SYS_ROOT=str(sys), SHELF_NO_LINKS="1")
    assert b.check(str(cui))["models"] == "copy"
    assert not b.folder_ok("relative/ComfyUI") and not b.folder_ok("/a/../etc") and b.folder_ok("/home/me/My ComfyUI")
    b.state["running"] = True
    b.bring_in(str(cui))
    assert b.state["ok"] and not b.state["running"], b.log
    env = dict(line.split("=", 1) for line in (p / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
    assert (p / "models/loras/style.safetensors").exists() and env["IMPORTED"] == str(cui)
    ran = calls.read_text().splitlines()
    assert "--userspec=1000:1000" in ran[0] and "-v /:/host" in ran[0]


def test_several_engines_each_in_its_own_container_on_its_own_port(project):
    """ENGINES in .env, on a machine without a GPU (for working on what several cards do): the engine again, for each."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True)
    assert "engine-2" not in run(project)[2]  # one, unless more are asked for
    with (p / ".env").open("a") as f:
        f.write("ENGINES=3\n")
    made = run(project)[2]
    services = [line.strip().rstrip(":") for line in made.splitlines() if line.startswith("  ") and not line.startswith("   ")]
    assert [x for x in services if not x.startswith("side-")] == ["engine", "engine-2", "engine-3", "api"]
    for i, port in ((2, 8289), (3, 8291)):  # 8290 is HADM's
        block = made.split(f"  engine-{i}:\n")[1].split("\n  ")[0:3]
        assert [b.strip() for b in block] == ["extends: { file: docker-compose.yml, service: engine }", f"container_name: comfyshelf-engine-{i}",
                                               f'environment: {{ PORT: "{port}" }}']
    assert 'environment: { ENGINE_URLS: "http://127.0.0.1:8288,http://127.0.0.1:8289,http://127.0.0.1:8291" }' in made.split("  api:\n")[1]
    (p / ".env").write_text((p / ".env").read_text().replace("ENGINES=3", "ENGINES=1"))
    assert "engine-2" not in run(project)[2]  # asked for one again: made again without them


def test_the_builder_starts_stops_and_rebuilds_every_engine(project, tmp_path, monkeypatch):
    """The Manager's buttons and Apply, on a machine with several engines: one build, and every engine restarted."""
    import importlib.util
    p, sys, path = project
    calls = tmp_path / "calls"
    (Path(path.split(":")[0]) / "docker").write_text(f'''#!/bin/sh
echo "$*" >> {calls}
[ "$*" = "compose config --services" ] && printf 'engine\\napi\\nengine-2\\nbuilder\\nengine-10\\nweb\\n'
[ "$*" = "compose --profile side config --services" ] && printf 'engine\\nside-1-1\\nside-2-1\\nside-1-2\\nside-2-2\\nside-1-10\\n'
case "$*" in "ps "*) [ -f {tmp_path}/up ] && cat {tmp_path}/up ;; esac
exit 0
''')
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    for f in ("comfyui.txt", "packs.txt"):
        (cfg / f).write_text("x\n")
    monkeypatch.setenv("PATH", path)
    monkeypatch.setenv("ENGINE_CONFIG", str(cfg))
    monkeypatch.chdir(p)
    spec = importlib.util.spec_from_file_location("builder", ROOT / "builder" / "builder.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    assert b.engines() == ["engine", "engine-2", "engine-10"]
    for action in ("stop", "start", "restart"):
        b.state["running"] = True
        b.engine(action)
        assert b.state["ok"], b.log
    b.state["running"] = True
    b.build()
    assert b.state["ok"], b.log
    ran = [c for c in calls.read_text().splitlines() if c != "compose config --services" and not c.startswith(("inspect ", "ps "))]
    assert ran == ["compose stop engine engine-2 engine-10", "compose up -d --no-deps engine engine-2 engine-10", "compose restart engine engine-2 engine-10",
                   "compose --progress plain build engine", "compose up -d --no-deps engine engine-2 engine-10"]
    # one card's engine alone (the Queue's and the Manager's Stop and Start for a card)
    calls.write_text("")
    for action in ("stop", "start"):
        b.state["running"] = True
        b.engine(action, "engine-2")
        assert b.state["ok"], b.log
    assert [c for c in calls.read_text().splitlines() if c != "compose config --services"] == ["compose stop engine-2", "compose up -d --no-deps engine-2"]
    # the engine that sees every card (Speed) is under a profile: started and stopped by name, with the profile
    calls.write_text("")
    for action in ("start", "stop"):
        b.state["running"] = True
        b.engine(action, b.SHARED)
        assert b.state["ok"], b.log
    assert calls.read_text().splitlines() == ["compose --profile speed up -d --no-deps engine-all", "compose --profile speed stop engine-all"]
    # the side engines (Counts beside the cards): the first N of each card started, the rest stopped; rebuilt when running
    assert b.sides() == ["side-1-1", "side-1-2", "side-1-10", "side-2-1", "side-2-2"]
    calls.write_text("")
    (tmp_path / "up").write_text("comfyshelf-side-1-1\ncomfyshelf-side-2-1\ncomfyshelf-side-1-2\ncomfyshelf-engine\n")
    b.state["running"] = True
    b.side({1: 1, 2: 1})  # each card's own number (Auto gives the card kept for Inspect more than the other)
    assert b.state["ok"], b.log
    b.state["running"] = True
    b.build()
    ran = [c for c in calls.read_text().splitlines() if "config --services" not in c and not c.startswith(("inspect ", "ps "))]
    assert ran == ["compose --profile side up -d --no-deps side-1-1 side-2-1", "compose --profile side stop side-1-2",
                   "compose --progress plain build engine", "compose up -d --no-deps engine engine-2 engine-10",
                   "compose --profile side up -d --no-deps side-1-1 side-2-1 side-1-2"]
    # which cards have an engine: asked of ./shelf on the machine, and set by it
    monkeypatch.setattr(b, "on_host", lambda *a, **kw: ["sh", "-c", 'printf "1 used card0\\n2 unused card1\\n"'] if a == ("cards", "--list") else ["sh", "-c", f"echo shelf {' '.join(a)} >> {calls}"])
    assert b.cards() == [{"n": 1, "used": True, "device": "card0"}, {"n": 2, "used": False, "device": "card1"}]
    for want in ([2], "all"):
        b.state["running"] = True
        b.set_cards(want)
        assert b.state["ok"], b.log
    assert calls.read_text().splitlines()[-2:] == ["shelf cards 2", "shelf cards all"]


def test_the_terminal_shows_what_matters(tmp_path):
    """./shelf's log in the terminal: the engine's work and problems, the app's warnings; requests and chatter left out."""
    fn = subprocess.run(["sed", "-n", "/^friendly()/,/^}/p", str(ROOT / "shelf")], capture_output=True, text=True, check=True).stdout
    logs = "\n".join(["comfyshelf-engine  | got prompt", "comfyshelf-engine  | Total VRAM 1024 MB",
                      'comfyshelf-api     | INFO:     127.0.0.1:44 - "GET /api/jobs HTTP/1.1" 200 OK',
                      "comfyshelf-api     | WARNING: 3 files unreadable", "comfyshelf-engine  | Traceback (most recent call last):",
                      "comfyshelf-builder | #5 building", "comfyshelf-engine  | [WARNING] Could not autodetect AIMDO implementation, assuming Nvidia",
                      "comfyshelf-engine  | Prompt executed in 4.2 seconds"]) + "\n"
    out = subprocess.run(["sh", "-c", fn + "\nfriendly"], input=logs, capture_output=True, text=True, check=True).stdout
    assert out.splitlines() == ["engine   got prompt", "shelf    WARNING: 3 files unreadable", "engine   Traceback (most recent call last):",
                                "engine   Prompt executed in 4.2 seconds"]


def test_remote_access_on_and_off(project):
    """./shelf remote on|off (the page's Access settings ask the builder for it): where the page answers."""
    p, sys, path = project
    for on, host in (("on", "0.0.0.0"), ("off", "127.0.0.1")):
        out = subprocess.run(["sh", "shelf", "remote", on], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys)}, capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stdout + out.stderr
        env = dict(line.split("=", 1) for line in (p / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
        assert env["WEB_HOST"] == host
    assert "this machine only" in out.stdout


def test_the_commands_take_their_arguments(project, tmp_path):
    """./shelf with nothing starts it and stays (here the stand-in's log ends at once); -d leaves it running; the
    command-line tools get their command and arguments; help lists the commands."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    calls = tmp_path / "calls"
    (Path(path.split(":")[0]) / "docker").write_text(f'#!/bin/sh\necho "$*" >> {calls}\nexit 0\n')

    def shelf(*args):
        out = subprocess.run(["sh", "shelf", *args], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys)},
                             capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        assert out.returncode == 0, out.stdout + out.stderr
        return out.stdout

    assert "Ctrl+C stops it" in shelf()
    assert "compose logs -f --tail 0 --no-color engine api builder" in calls.read_text()
    assert "./shelf stop stops it" in shelf("-d")
    shelf("move", "--dry-run")
    assert calls.read_text().splitlines()[-1] == "compose exec api python -m app move --dry-run"
    helped = shelf("help")
    assert "./shelf remote on|off" in helped and "#" not in helped


def test_an_older_install_is_moved_into_place(project, tmp_path):
    """An install from before (its data/ folder, settings pointing at folders, one of them since moved): moved into
    the ComfyUI-like layout on the next start, the settings gone."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    old = p / "data"
    for f, body in {"models/checkpoints/a.safetensors": "m", "comfy/output/x/1.png": "i", "comfy/user/default/workflows/w.json": "{}",
                    "comfy/input/in.png": "n", "shelf/comfyshelf.sqlite": "d",
                    "shelf/templates/t.json": "{}", "engine/packs.txt": "# p\n", "library/old.png": "l"}.items():
        (old / f).parent.mkdir(parents=True, exist_ok=True)
        (old / f).write_text(body)
    (p / ".env").write_text((p / ".env").read_text() + "DATA_DIR=/gone/shelf/data\nMODELS_DIR=/gone/shelf/data/models\nLIBRARY_DIR=/gone/library\n")
    out = subprocess.run(["sh", "shelf", "hardware"], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys)}, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stdout + out.stderr
    for f, body in {"models/checkpoints/a.safetensors": "m", "output/x/1.png": "i", "user/default/workflows/w.json": "{}", "input/in.png": "n",
                    ".shelf/app/comfyshelf.sqlite": "d", "user/templates/t.json": "{}",
                    ".shelf/engine/packs.txt": "# p\n", "output/library/old.png": "l"}.items():
        assert (p / f).read_text() == body, f
    assert not old.exists()
    env = (p / ".env").read_text()
    assert "DATA_DIR=" not in env and "MODELS_DIR=" not in env and "LIBRARY_DIR=" not in env


def test_installs_found_for_the_page(project, tmp_path):
    """./shelf import --find: the ComfyUI installs under your home (the page offers to bring one in)."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    home = tmp_path / "home"
    cui = comfyui(home / "AI")
    out = subprocess.run(["sh", "shelf", "import", "--find"], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys), "HOME": str(home)},
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert str(cui) in out.stdout.splitlines()


def test_a_retired_pack_leaves_your_list(project):
    """A pack ComfyShelf once built in and no longer needs (engine/retired.txt) is taken out of packs.txt at a start."""
    p = project[0]
    (p / ".shelf" / "engine").mkdir(parents=True)
    (p / ".shelf" / "engine" / "packs.txt").write_text("# mine\nhttps://github.com/x/Keep abc\n# the old queue\nhttps://github.com/QuietNoise/comfyui_queue_manager 5dd2dbdf\n")
    said, _, _ = run(project)
    packs = (p / ".shelf" / "engine" / "packs.txt").read_text()
    assert "x/Keep abc" in packs and "queue_manager" not in packs and "no longer needs" in said


def test_dev_mode_holds_for_later_commands(project):
    """./shelf dev mounts the code live (compose.dev.yml); a later command that recreates a container (the page,
    when its reach changes) keeps it so, until ./shelf puts the built images back."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True)
    seen = p / "docker.log"
    (Path(path.split(":")[0]) / "docker").write_text(f'#!/bin/sh\necho "$COMPOSE_FILE|$*" >> {seen}\nexit 0\n')
    go = lambda *a: subprocess.run(["sh", "shelf", *a], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys)}, capture_output=True, text=True, timeout=60)
    last = lambda what: [l for l in seen.read_text().splitlines() if what in l][-1].split("|")[0]
    go("dev", "-d")
    assert last("compose up -d --build").endswith(":compose.dev.yml")
    go("remote", "on")
    assert last("--no-deps web").endswith(":compose.dev.yml")  # still the live page
    git = Path(path.split(":")[0]) / "git"  # the page's Update button, and other commands that start it again
    git.write_text(f'#!/bin/sh\necho "git $*" >> {seen}\nexit 0\n')
    git.chmod(0o755)
    for again in (("update", "-d"), ("restart",)):
        before = len(seen.read_text().splitlines())
        go(*again)
        lines = seen.read_text().splitlines()[before:]
        ups = [x for x in lines if "compose up -d --build" in x]
        assert ups and all(x.split("|")[0].endswith(":compose.dev.yml") for x in ups), (again, lines)
        assert again[0] != "update" or any(x.startswith("git merge --ff-only") for x in lines)
        assert "SHELF_DEV=1" in (p / ".env").read_text()
    go("-d")
    go("remote", "off")
    assert "compose.dev.yml" not in last("--no-deps web")


def test_the_builder_answers_the_app_only(monkeypatch, tmp_path):
    """The builder (Docker, the host's folders) refuses a request a web page made, or one sent to another name of
    its address (DNS rebinding); the app's own requests go through. And .env takes a value as is: a folder name is
    never read as a command."""
    import http.client
    import importlib.util
    import threading
    from http.server import ThreadingHTTPServer
    monkeypatch.setenv("ENGINE_CONFIG", str(tmp_path / "cfg"))
    spec = importlib.util.spec_from_file_location("builder", ROOT / "builder" / "builder.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), b.Handler)
    b.LOCAL_HOSTS.add(f"127.0.0.1:{srv.server_port}")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        def send(method, path, headers, body=None):
            h = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
            h.request(method, path, body=body, headers=headers)
            r = h.getresponse()
            return r.status
        page = {"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site", "Content-Type": "text/plain"}
        assert send("POST", "/remote", page, '{"on": true}') == 403
        assert send("POST", "/build", {"Host": f"evil.example:{srv.server_port}"}) == 403  # rebinding
        assert send("GET", "/import/find", {"Sec-Fetch-Site": "same-site"}) == 403
        assert send("POST", "/engine/nope", {}) == 404  # the app's: no Origin, to 127.0.0.1
    finally:
        srv.shutdown()
    fn = subprocess.run(["sed", "-n", "/^setenv()/,/^}/p", str(ROOT / "shelf")], capture_output=True, text=True, check=True).stdout
    (tmp_path / ".env").write_text("A=1\nIMPORTED=/old\n")
    bad = "/x|;1e touch " + str(tmp_path / "pwned") + ";#"
    subprocess.run(["bash", "-c", fn + '\nsetenv IMPORTED "$1"', "_", bad], cwd=tmp_path, check=True)
    assert not (tmp_path / "pwned").exists() and f"IMPORTED={bad}" in (tmp_path / ".env").read_text().splitlines()


def test_nvidia_named_by_hand_still_follows_its_build_and_driver(project, tmp_path):
    """HARDWARE=nvidia: NVIDIA_BUILD set afterwards, or a newer driver, is looked at again (it used to be skipped)."""
    p = project[0]
    extra = _nvidia(project, tmp_path, "580.65.06", "NVIDIA Something New")
    (p / ".env").write_text((p / ".env").read_text().replace("HARDWARE=auto\n", "HARDWARE=nvidia\n"))
    assert run(project, **extra)[1]["TORCH"] == "cu128"
    (p / ".env").write_text((p / ".env").read_text().replace("NVIDIA_BUILD=\n", "NVIDIA_BUILD=cu132\n"))
    assert run(project, **extra)[1]["TORCH"] == "cu132"
    assert "services:" in (p / "compose.hardware.yml").read_text() and not (p / "compose.hardware.yml.new").exists()


@pytest.mark.parametrize("hw, cache, comfy, want", [
    ("--cpu", "", "", "--cache-classic"),                       # auto on the CPU: a model is never loaded twice
    ("", "auto", "", None),                                     # a GPU: ComfyUI's own default
    ("--cpu", "ram", "", None),
    ("", "lru:20", "", "--cache-lru 20"),
    ("--cpu", "none", "", "--cache-none"),
    ("--cpu", "auto", "--cache-ram 4", None),                   # named in COMFY_ARGS: that one
    ("--cpu", "nonsense", "", "--cache-classic"),
])
def test_the_engines_cache_follows_the_hardware_and_the_setting(tmp_path, hw, cache, comfy, want):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "python").write_text('#!/bin/sh\necho "$*"\n')
    (bin_ / "python").chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "DATA": str(tmp_path / "data"), "HOST": "127.0.0.1",
           "PORT": "1", "MODELS": "/models", "HW_ARGS": hw, "ENGINE_CACHE": cache, "COMFY_ARGS": comfy}
    out = subprocess.run(["sh", str(ROOT / "engine/start.sh")], env=env, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    args = out.stdout.split()
    got = [" ".join(args[i:i + (2 if a in ("--cache-lru", "--cache-ram") else 1)]) for i, a in enumerate(args) if a.startswith("--cache")]
    assert got == [x for x in (want, comfy) if x]
    assert ("not one of" in out.stderr) == (cache == "nonsense")


def test_the_services_key_is_made_once_and_env_is_its_owners_only(project):
    """SHELF_TOKEN (app/shelf_token.py): the engines, the builder and HADM ask it of every request. Made the first time,
    kept after; .env, which holds it, readable by its owner only."""
    (project[1] / "class" / "drm").mkdir(parents=True)
    (project[0] / ".env").chmod(0o644)  # an install from before the key
    _, env, _ = run(project)
    key = env["SHELF_TOKEN"]
    assert len(key) == 48 and int(key, 16) >= 0
    assert (project[0] / ".env").stat().st_mode & 0o777 == 0o600
    assert run(project)[1]["SHELF_TOKEN"] == key
    p, sys, path = project
    said = subprocess.run(["sh", "shelf", "comfyui"], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys)},
                          capture_output=True, text=True, timeout=60).stdout
    assert f"http://127.0.0.1:8288/?shelf_token={key}" in said


def test_docker_desktop_shares_a_network_of_its_own_and_has_a_helper(project, tmp_path):
    """Docker Desktop (macOS, Windows): no network_mode host there. The containers share one network of their own
    (compose.desktop.yml, added to COMPOSE_FILE) and every engine joins it; the computer's address is written for the
    builder, whose ./shelf runs through the helper on the computer (agent/agent.py)."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True)
    (Path(path.split(":")[0]) / "docker").write_text('#!/bin/sh\n[ "$1" = info ] && echo "Docker Desktop"\nexit 0\n')
    with (p / ".env").open("a") as f:
        f.write("ENGINES=2\n")
    _, env, made = run(project)
    assert env["DESKTOP"] == "1" and env["COMPOSE_FILE"] == "docker-compose.yml:compose.hardware.yml:compose.desktop.yml:compose.extensions.yml"
    assert env["LAN_ADDRESS"]
    assert 'network_mode: "service:net"' in made.split("  engine-2:\n")[1].split("\n  api:")[0]
    (Path(path.split(":")[0]) / "docker").write_text('#!/bin/sh\nexit 0\n')
    _, env, made = run(project)  # Linux again: as ever
    assert env["DESKTOP"] == "0" and env["COMPOSE_FILE"] == "docker-compose.yml:compose.hardware.yml:compose.extensions.yml" and "network_mode" not in made


def test_the_helper_runs_only_the_builders_shelf_commands_for_it(tmp_path, monkeypatch):
    """agent/agent.py: ./shelf's output streamed back and how it ended; refused without the key, from a page, to
    another name, or for a command the builder never runs. builder/to_host.py is its client."""
    import importlib.util
    import threading
    root = tmp_path / "shelf"
    (root / "agent").mkdir(parents=True)
    shutil.copy(ROOT / "agent/agent.py", root / "agent/agent.py")
    (root / "shelf").write_text('#!/bin/sh\necho "shelf $*"\necho "SETTING=$SETTING"\n[ "$1" = cards ] && exit 3\nexit 0\n')
    (root / ".env").write_text("SHELF_TOKEN=k3y\nAGENT_PORT=0\n")
    spec = importlib.util.spec_from_file_location("agent", root / "agent/agent.py")
    agent = importlib.util.module_from_spec(spec); spec.loader.exec_module(agent)
    server = agent.ThreadingHTTPServer(("127.0.0.1", 0), agent.Handler)
    port = server.server_address[1]
    agent.HOSTS = {f"127.0.0.1:{port}", f"host.docker.internal:{port}"}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    spec = importlib.util.spec_from_file_location("to_host", ROOT / "builder/to_host.py")
    to_host = importlib.util.module_from_spec(spec); spec.loader.exec_module(to_host)
    monkeypatch.setenv("AGENT_URL", f"http://127.0.0.1:{port}")
    monkeypatch.setenv("SHELF_TOKEN", "k3y")
    import contextlib, io
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert to_host.main(["SETTING=on", "--", "remote", "on"]) == 0
        assert to_host.main(["--", "cards", "--list"]) == 3
    assert "shelf remote on" in out.getvalue() and "SETTING=on" in out.getvalue() and "shelf cards --list" in out.getvalue()
    assert to_host.main(["--", "password"]) == 1  # not the builder's
    monkeypatch.setenv("SHELF_TOKEN", "wrong")
    assert to_host.main(["--", "remote", "on"]) == 1
    import urllib.error, urllib.request
    for headers in ({"x-shelf-token": "k3y", "origin": "https://evil.example"}, {"x-shelf-token": "k3y", "host": f"evil.example:{port}"}):
        try:
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/shelf", data=b'{"args": ["remote", "on"]}', headers=headers))
            raise AssertionError("not refused")
        except urllib.error.HTTPError as e:
            assert e.code == 403
    server.shutdown()


def wsl(project, tmp_path, ids: list[str], nvidia: list[tuple[str, str]] = ()):
    """A Windows PC through WSL2: Windows' display devices (PowerShell), WSL's GPU device, nvidia-smi."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    bin_ = Path(path.split(":")[0])
    lines = "".join(f"echo 'PCI\\\\VEN_{v}&DEV_{d}&SUBSYS_00000000&REV_00\\\\4&1A2B3C4D&0&0008\r'\n" for v, d in (i.split(":") for i in ids))
    (bin_ / "powershell.exe").write_text("#!/bin/sh\n" + lines)
    (bin_ / "powershell.exe").chmod(0o755)
    smi = "".join(f"echo '{x}'\n" for x in ([str(i) for i in range(len(nvidia))]))
    names = "".join(f"echo '{n}'\n" for n, _ in nvidia)
    drivers = "".join(f"echo '{d}'\n" for _, d in nvidia)
    (bin_ / "nvidia-smi").write_text(f'#!/bin/sh\ncase "$*" in *index*) {smi or ":"} ;; *name*) {names or ":"} ;; *driver*) {drivers or ":"} ;; esac\n')
    (bin_ / "nvidia-smi").chmod(0o755)
    (tmp_path / "dxg").write_text("")
    return {"SHELF_HOST_OS": "wsl", "DXG": str(tmp_path / "dxg")}


def test_windows_two_intel_arc_cards_get_an_engine_each_through_wsl(project, tmp_path):
    """WSL2: Windows names the GPUs; each Arc card gets an engine held to it by Level Zero's mask (counted among every
    Intel GPU: the integrated one first here), with WSL's GPU device and libraries."""
    env = wsl(project, tmp_path, ["8086:A780", "8086:E20B", "8086:E20B"])
    out, vals, made = run(project, **env)
    assert vals["HW_USED"] == "intel" and vals["TORCH"] == "xpu", out
    assert "devices: [/dev/dxg:/dev/dxg]" in made and "volumes: [/usr/lib/wsl:/usr/lib/wsl:ro]" in made
    first = made.split("  engine:\n")[1].split("\n  engine-2:")[0]
    assert 'environment: { ZE_AFFINITY_MASK: "1" }' in first
    assert 'ZE_AFFINITY_MASK: "2"' in made.split("  engine-2:\n")[1].split("\n  engine-all:")[0]
    assert "/dev/dri" not in made


def test_windows_nvidia_through_wsl_as_on_linux(project, tmp_path):
    """WSL2 with NVIDIA's driver: nvidia-smi says the cards and the driver; Docker's GPU reservations name the card."""
    env = wsl(project, tmp_path, ["10DE:2684"], nvidia=[("NVIDIA GeForce RTX 4090", "591.44")])
    out, vals, made = run(project, NVIDIA_DOCKER="1", **env)
    assert vals["HW_USED"] == "nvidia" and vals["TORCH"] == "cu132", out
    assert "driver: nvidia, count: all" in made


def test_windows_with_no_gpu_device_or_amd_is_the_cpu(project, tmp_path):
    env = wsl(project, tmp_path, ["1002:744C"])
    assert run(project, **env)[1]["HW_USED"] == "cpu"
    env["DXG"] = str(tmp_path / "none")
    assert run(project, **env)[1]["HW_USED"] == "cpu"


def test_a_mac_with_apple_silicon_runs_the_engine_as_a_program_on_its_gpu(project):
    """macOS: Docker cannot reach Apple's GPU, so the engine is a program there (engine/native.sh). Its container is
    never started, the API reaches it on the Mac, and the builder has ./shelf build and restart it."""
    p, sys, path = project
    bin_ = Path(path.split(":")[0])
    (bin_ / "uname").write_text('#!/bin/sh\ncase "$1" in -m) echo arm64 ;; *) echo Darwin ;; esac\n')
    (bin_ / "uname").chmod(0o755)
    (bin_ / "docker").write_text('#!/bin/sh\n[ "$1" = info ] && echo "Docker Desktop"\nexit 0\n')
    out, vals, made = run(project, SHELF_HOST_OS="")   # the host as uname says: a Mac
    assert vals["HW_USED"] == "mps" and vals["DESKTOP"] == "1", out
    assert "Apple's GPU" in out
    engine = made.split("  engine:\n")[1].split("\n  api:")[0]
    assert "profiles: [container]" in engine
    assert 'COMFY_URL: "http://host.docker.internal:8288"' in made and "depends_on: !reset []" in made
    assert 'NATIVE_ENGINE: "1"' in made.split("  builder:\n")[1]
    (bin_ / "uname").write_text('#!/bin/sh\ncase "$1" in -m) echo x86_64 ;; *) echo Darwin ;; esac\n')
    assert run(project, SHELF_HOST_OS="")[1]["HW_USED"] == "cpu"  # an Intel Mac: the CPU, in Docker


def shelf_cmd(project, *args):
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    return subprocess.run(["sh", "shelf", *args], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys)},
                          capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)


def env_of(p: Path) -> dict[str, str]:
    return dict(line.split("=", 1) for line in (p / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))


def test_your_data_moves_to_a_folder_of_its_own_and_the_rest_stays(project, tmp_path):
    """./shelf data FOLDER: the images, uploads, workflows and the database move there; the code, the models and the
    checkers' weights stay. ./shelf data . brings them back."""
    p = project[0]
    for f, b in {"output/images/a.png": b"png", "input/face.png": b"in", "user/default/workflows/w.json": b"{}",
                 ".shelf/app/comfyshelf.sqlite": b"db", ".shelf/app/thumbs/a.webp": b"t", ".shelf/app/models/scorer.bin": b"w",
                 "models/checkpoints/m.safetensors": b"m"}.items():
        (p / f).parent.mkdir(parents=True, exist_ok=True)
        (p / f).write_bytes(b)
    private = tmp_path / "private" / "shelf"
    out = shelf_cmd(project, "data", str(private))
    assert out.returncode == 0, out.stdout + out.stderr
    for f in ("output/images/a.png", "input/face.png", "user/default/workflows/w.json", ".shelf/app/comfyshelf.sqlite", ".shelf/app/thumbs/a.webp"):
        assert (private / f).exists() and not (p / f).exists(), f
    assert (p / ".shelf/app/models/scorer.bin").exists() and not (private / ".shelf/app/models/scorer.bin").exists()
    assert (p / "models/checkpoints/m.safetensors").exists() and (private / ".comfyshelf-data").exists()
    assert env_of(p)["DATA_FOLDER"] == str(private.resolve()) and not (p / "output").exists()
    assert "Run ./shelf to start it." in out.stdout
    assert shelf_cmd(project, "hardware").returncode == 0 and not (p / "output").exists()   # started: the data folder is used
    assert str(private.resolve()) in shelf_cmd(project, "data").stdout
    out = shelf_cmd(project, "data", ".")
    assert out.returncode == 0, out.stdout + out.stderr
    assert (p / "output/images/a.png").read_bytes() == b"png" and (p / ".shelf/app/comfyshelf.sqlite").exists()
    assert "DATA_FOLDER" not in env_of(p) and not private.exists()


def test_a_locked_or_missing_data_folder_starts_nothing(project, tmp_path):
    """Without it, Docker would make empty folders in its place and new images would land outside its lock."""
    private = tmp_path / "private" / "shelf"
    assert shelf_cmd(project, "data", str(private)).returncode == 0
    (private / ".comfyshelf-data").unlink()   # what a locked folder looks like: its files are not there
    out = shelf_cmd(project, "hardware")
    assert out.returncode != 0 and f"{private.resolve()}, is not available" in out.stderr
    assert not (private / "output").exists() or not any((private / "output").iterdir())
    out = shelf_cmd(project, "data", str(tmp_path / "elsewhere"))
    assert out.returncode != 0 and "is not available" in out.stderr


def test_a_new_install_uses_a_data_folder_from_before_and_never_mixes_two(project, tmp_path):
    p = project[0]
    old = tmp_path / "private" / "shelf"
    (old / ".shelf/app").mkdir(parents=True)
    (old / ".shelf/app/comfyshelf.sqlite").write_bytes(b"db")
    (old / ".comfyshelf-data").write_text("")
    out = shelf_cmd(project, "data", str(old))
    assert out.returncode == 0 and "now uses the data in" in out.stdout and env_of(p)["DATA_FOLDER"] == str(old.resolve())
    assert shelf_cmd(project, "data", ".").returncode == 0   # back here, with that data
    assert (p / ".shelf/app/comfyshelf.sqlite").read_bytes() == b"db"
    (old / ".shelf/app").mkdir(parents=True)
    (old / ".shelf/app/comfyshelf.sqlite").write_bytes(b"another")
    (old / ".comfyshelf-data").write_text("")
    out = shelf_cmd(project, "data", str(old))
    assert out.returncode != 0 and "Both" in out.stderr and "DATA_FOLDER" not in env_of(p)
    (tmp_path / "busy").mkdir()
    (tmp_path / "busy/x").write_text("")
    out = shelf_cmd(project, "data", str(tmp_path / "busy"))
    assert out.returncode != 0 and "has files already" in out.stderr


def test_every_mount_of_your_data_follows_the_data_folder():
    """docker-compose.yml: the output, input, user, the app's and the editor's data come from DATA_FOLDER (this folder when it is
    empty); the models and the checkers' weights always from the install."""
    import re
    mounts = re.findall(r"^\s+- (\$\{DATA_FOLDER:-\.\}|\.)(/[^:\s]*):(/(?:comfy|comfyui|data)\b[^\s:]*)", (ROOT / "docker-compose.yml").read_text(), re.M)
    assert len(mounts) >= 10
    for base, src, _ in mounts:
        mine = re.fullmatch(r"/(output|input|user|user/templates|\.shelf/app)", src) is not None
        assert (base == "${DATA_FOLDER:-.}") == mine, (base, src)


def first_start(project, answers: str):
    """./shelf -d the first time (no .env yet), with someone answering the questions (SHELF_ASK)."""
    p, sys, path = project
    (p / ".env").unlink()
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    return subprocess.run(["sh", "shelf", "-d"], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys), "SHELF_ASK": "1"},
                          input=answers, capture_output=True, text=True, timeout=60)


def test_the_first_start_asks_where_your_data_goes(project, tmp_path):
    """Enter keeps it here; a folder that cannot be used is asked again; the one given is used from the start."""
    p = project[0]
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "x").write_text("")
    private = tmp_path / "private" / "shelf"
    out = first_start(project, f"{busy}\n{private}\n")
    assert out.returncode == 0, out.stdout + out.stderr
    assert "Where should ComfyShelf keep your images" in out.stdout and "has files already" in out.stdout
    assert env_of(p)["DATA_FOLDER"] == str(private.resolve()) and (private / ".comfyshelf-data").exists()
    assert (private / "output").is_dir() and not (p / "output").exists()
    out = subprocess.run(["sh", "shelf", "-d"], cwd=p, env={**os.environ, "PATH": project[2], "SYS_ROOT": str(project[1]), "SHELF_ASK": "1"},
                         input="", capture_output=True, text=True, timeout=60)
    assert out.returncode == 0 and "Where should" not in out.stdout   # answered once: not asked again


def test_enter_at_the_first_start_keeps_everything_here(project):
    p = project[0]
    out = first_start(project, "\n")
    assert out.returncode == 0, out.stdout + out.stderr
    assert "DATA_FOLDER" not in env_of(p) or not env_of(p)["DATA_FOLDER"]
    assert (p / "output").is_dir() and (p / ".shelf/app").is_dir()


def test_the_first_start_asks_who_reaches_the_page_and_roots_password(project):
    """Other devices, and root's password (typed twice, set once the app runs): what a machine without a screen
    needs before anyone can use it."""
    p = project[0]
    out = first_start(project, "\ny\nshort\nlongenough\ndifferent\nlongenough\nlongenough\n")
    assert out.returncode == 0, out.stdout + out.stderr
    assert env_of(p)["WEB_HOST"] == "0.0.0.0"
    assert "at least 8 characters" in out.stdout and "differ" in out.stdout and "Root's password is set." in out.stdout
    assert "longenough" not in out.stdout + out.stderr


def test_the_first_start_asks_again_until_it_is_answered(project):
    """Stopped at a question (Ctrl+C), the next start asks again, from what is set by then; a start with nobody to
    answer keeps the defaults and asks no more."""
    p, sys, path = project
    (p / ".env").unlink()
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    go = lambda *a, **e: subprocess.run(["sh", "shelf", *a], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys), **e},
                                        input="", capture_output=True, text=True, timeout=60)
    assert go("hardware").returncode == 0 and env_of(p)["FIRST_START"] == "1"   # .env made, nothing asked yet
    assert "First start" in go("-d", SHELF_ASK="1").stdout and env_of(p)["FIRST_START"] == "0"
    (p / ".env").unlink()
    go("hardware")
    assert "First start" not in go("-d").stdout and env_of(p)["FIRST_START"] == "0"   # nobody there: the defaults


def a_comfyshelf(tmp_path):
    s = tmp_path / "laptop-shelf"
    (s / ".shelf/app").mkdir(parents=True)
    (s / "shelf").write_text("")
    (s / ".shelf/app/comfyshelf.sqlite").write_bytes(b"")
    return s


def importing(project, *args, running="true"):
    """./shelf import ARGS, with a stand-in docker that says whether ComfyShelf runs and logs what it is asked."""
    p, sys, path = project
    log = p.parent / "docker.log"
    docker = Path(path.split(":")[0]) / "docker"
    docker.write_text(f'#!/bin/sh\necho "$*" >> {log}\n[ "$1" = inspect ] && echo {running}\nexit 0\n')
    out = subprocess.run(["sh", "shelf", "import", *args], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys)},
                         capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    return out, log.read_text() if log.exists() else ""


def test_another_comfyshelf_is_imported_by_its_page_address_through_the_running_one(project):
    out, log = importing(project, "http://laptop:8865", "--only", "images,users")
    assert out.returncode == 0, out.stdout + out.stderr
    assert "exec -T api python -m app import http://laptop:8865 --only images,users" in log


@pytest.mark.parametrize("address", ["laptop:8865", "https://box.tailnet.ts.net"])
def test_an_address_needs_no_scheme_and_may_be_https(project, address):
    _, log = importing(project, address)
    assert f"python -m app import {address}" in log


def test_importing_needs_comfyshelf_running_here(project):
    out, log = importing(project, "http://laptop:8865", running="false")
    assert out.returncode != 0 and "ComfyShelf is not running here" in out.stdout + out.stderr and "python -m app" not in log


def test_a_comfyshelf_folder_is_asked_for_by_its_page_address(project, tmp_path):
    out, log = importing(project, str(a_comfyshelf(tmp_path)))
    assert out.returncode != 0 and "with its page address" in out.stdout + out.stderr and "python -m app" not in log


def test_a_move_cut_short_is_finished_by_running_it_again(project, tmp_path):
    """A full disk or a drive pulled out stopped the move half way: part of output/ is there, the rest here. The same
    command again moves the rest, into the folders already there."""
    p = project[0]
    for f in ("output/images/a.png", "output/images/b.png", "input/face.png", ".shelf/app/comfyshelf.sqlite"):
        (p / f).parent.mkdir(parents=True, exist_ok=True)
        (p / f).write_bytes(f.encode())
    to = tmp_path / "data"
    (to / "output" / "images").mkdir(parents=True)
    (to / "output" / "images" / "a.png").write_bytes(b"output/images/a.png")  # moved before it stopped
    (to / "output" / "images" / "b.png").write_bytes(b"half")                  # cut off half way
    (to / ".comfyshelf-moving").write_text(str(p.resolve()) + "\n")
    out = shelf_cmd(project, "data", str(to))
    assert out.returncode == 0, out.stdout + out.stderr
    for f in ("output/images/a.png", "output/images/b.png", "input/face.png", ".shelf/app/comfyshelf.sqlite"):
        assert (to / f).read_bytes() == f.encode() and not (p / f).exists(), f
    assert not (to / ".comfyshelf-moving").exists() and (to / ".comfyshelf-data").exists()


def test_a_move_to_a_disk_without_room_moves_nothing(project, tmp_path):
    p, sys, path = project
    (p / "output" / "a.png").parent.mkdir(parents=True, exist_ok=True)
    (p / "output" / "a.png").write_bytes(b"x" * 4096)
    bin_ = Path(path.split(":")[0])
    (bin_ / "df").write_text('#!/bin/sh\nfor a; do last=$a; done\necho "Filesystem 1024-blocks Used Available Capacity Mounted"\n'
                             'case $last in *small*) echo "/dev/small 10 9 1 90% /small" ;; *) echo "/dev/main 999999 1 999998 1% /" ;; esac\n')
    (bin_ / "df").chmod(0o755)
    out = shelf_cmd(project, "data", str(tmp_path / "small"))
    assert out.returncode != 0 and "Nothing was moved" in out.stdout + out.stderr
    assert (p / "output" / "a.png").exists() and not (tmp_path / "small" / "output" / "a.png").exists()


def _folder_cmd(p, sys, path, *args, extra_path=""):
    out = subprocess.run(["sh", "shelf", "folder", *args], cwd=p, env={**os.environ, "PATH": f"{extra_path}{path}", "SYS_ROOT": str(sys)},
                         capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    vals = dict(line.split("=", 1) for line in (p / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
    return out.returncode, out.stdout + out.stderr, vals


def test_a_model_folder_has_a_marker_and_a_role_and_off_clears_it(project, tmp_path):
    """./shelf folder 2 FOLDER ROLE: the folder gets a marker whose id goes in .env (ComfyShelf uses the folder only
    where it finds it); set again, the same id; off clears it; a folder that is not there is refused."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    arch = tmp_path / "drive" / "models"
    arch.mkdir(parents=True)
    shelf = lambda *a: _folder_cmd(p, sys, path, *a)  # noqa: E731
    code, said, env = shelf("2", str(arch), "backup")
    assert code == 0 and f"Model folder 2 is {arch} (backup)." in said, said
    marker = (arch / ".comfyshelf-folder").read_text().strip()
    assert env["MODELS2_DIR"] == str(arch) and env["MODELS2_ID"] == marker and len(marker) == 16 and env["MODELS2_ROLE"] == "backup"
    src, sub = env["MODELS2_SOURCE"], env["MODELS2_SUB"]
    assert str(arch) == (f"{src}/{sub}" if sub else src)  # the folder, or its drive's mount point and the way down from it
    env = shelf("2", str(arch), "main")[2]
    assert env["MODELS2_ID"] == marker and env["MODELS2_ROLE"] == "main"  # set again: the same folder, another role
    assert shelf("2", str(arch), "cache")[0] != 0
    code, said, env = shelf("2", "off")
    assert code == 0 and env["MODELS2_DIR"] == "" and env["MODELS2_ID"] == "" and (arch / ".comfyshelf-folder").exists()
    code, said, _ = shelf("3", str(tmp_path / "not-mounted" / "models"))
    assert code != 0 and "does not exist" in said and "on the system disk" in said
    assert not (tmp_path / "not-mounted").exists()  # nothing made where a drive that is not mounted would be


def test_an_archive_from_before_model_folders_becomes_folder_2_a_backup(project, tmp_path):
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    arch = tmp_path / "drive" / "models"
    arch.mkdir(parents=True)
    (arch / ".comfyshelf-archive").write_text("0123456789abcdef\n")
    _folder_cmd(p, sys, path, "2")  # (.env made)
    with open(p / ".env", "a") as f:
        f.write(f"ARCHIVE_DIR={arch}\nARCHIVE_SOURCE={arch}\nARCHIVE_SUB=\nARCHIVE_ID=0123456789abcdef\n")
    code, said, env = _folder_cmd(p, sys, path, "2")
    assert code == 0 and f"Model folder 2 is {arch} (backup)." in said, said
    assert env["MODELS2_ID"] == "0123456789abcdef" and env["ARCHIVE_ID"] == "" and (arch / ".comfyshelf-folder").exists()


def test_a_folder_moved_elsewhere_takes_its_models_and_stays_the_same_folder(project, tmp_path):
    """Set to another folder: the models move there, its marker keeps the folder's id (what the API listed stays
    right), a model the new folder has already is not copied twice, and one that differs stays where it was."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    shelf = lambda *a: _folder_cmd(p, sys, path, *a)  # noqa: E731
    _, _, env = shelf("2", str(old), "archive")
    first = env["MODELS2_ID"]
    for rel, data in {"checkpoints/SDXL/a.safetensors": b"a" * 10, "loras/Pony/b.safetensors": b"b" * 5,
                      "loras/Pony/b.preview.png": b"p", "vae/same.safetensors": b"s" * 3, "vae/clash.safetensors": b"x" * 4}.items():
        (old / rel).parent.mkdir(parents=True, exist_ok=True)
        (old / rel).write_bytes(data)
    (new / "vae").mkdir()
    (new / "vae" / "same.safetensors").write_bytes(b"s" * 3)
    (new / "vae" / "clash.safetensors").write_bytes(b"y" * 7)
    code, said, env = shelf("2", str(new), "archive")
    assert code == 0 and "3 models moved." in said and "Kept in" in said, said
    assert env["MODELS2_DIR"] == str(new) and env["MODELS2_ID"] == first == (new / ".comfyshelf-folder").read_text().strip()
    assert (new / "checkpoints/SDXL/a.safetensors").read_bytes() == b"a" * 10 and (new / "loras/Pony/b.preview.png").exists()
    assert sorted(str(f.relative_to(old)) for f in old.rglob("*") if f.is_file()) == ["vae/clash.safetensors"]
    assert not (old / "checkpoints").exists() and not list(new.rglob("*.part"))


def test_a_model_folder_is_made_on_a_drive_of_its_own(project, tmp_path):
    """A folder that is not there yet, on a mounted drive: made, then set like any other."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    drive = tmp_path / "drive"
    drive.mkdir()
    bin_ = tmp_path / "df-bin"
    bin_.mkdir()
    (bin_ / "df").write_text(f'#!/bin/sh\necho "Filesystem 1024-blocks Used Available Capacity Mounted on"\n'
                             f'case "$2" in {drive}*) echo "/dev/sdb1 1 1 1 1% {drive}" ;; *) echo "/dev/root 1 1 1 1% /" ;; esac\n')
    (bin_ / "df").chmod(0o755)
    arch = drive / "ComfyShelf" / "models"
    code, said, env = _folder_cmd(p, sys, path, "3", str(arch), "main", extra_path=f"{bin_}:")
    assert code == 0 and (arch / ".comfyshelf-folder").exists(), said
    assert env["MODELS3_SOURCE"] == str(drive) and env["MODELS3_SUB"] == "ComfyShelf/models"


def test_the_engine_reads_every_model_folder_mains_first(tmp_path):
    """Folders 2 and 3 (./shelf folder) are model folders of the engine: mains first, then the archive or backup, so
    a stored model is listed and loads from there while its drive is mounted. Without them, nothing is added."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "python").write_text('#!/bin/sh\necho "$*"\n')
    (bin_ / "python").chmod(0o755)
    (tmp_path / "models" / "ipadapter").mkdir(parents=True)  # a node pack's folder in the built-in one
    env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "DATA": str(tmp_path / "data"), "HOST": "127.0.0.1",
           "PORT": "1", "MODELS": str(tmp_path / "models"), "HW_ARGS": "", "TEMP_DIR": str(tmp_path / "tmp")}
    run_ = lambda e: subprocess.run(["sh", str(ROOT / "engine/start.sh")], env=e, capture_output=True, text=True, timeout=30)  # noqa: E731
    assert "--extra-model-paths-config" not in run_(env).stdout
    out = run_({**env, "MODELS2_ID": "0123456789abcdef", "MODELS2_SUB": "shelf", "MODELS2_ROLE": "backup",
                "MODELS3_ID": "fedcba9876543210", "MODELS3_ROLE": "main"})
    args = out.stdout.split()
    conf = Path(args[args.index("--extra-model-paths-config") + 1]).read_text()
    assert conf.index('base_path: "/models3"') < conf.index('base_path: "/models2/shelf"')  # the main first
    assert "  loras: loras" in conf and "  diffusion_models: diffusion_models" in conf and "  ipadapter: ipadapter" in conf


def _output_cmd(p, sys, path, *args):
    out = subprocess.run(["sh", "shelf", "output", *args], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys)},
                         capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    vals = dict(line.split("=", 1) for line in (p / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
    return out.returncode, out.stdout + out.stderr, vals


def test_the_output_folder_moves_elsewhere_with_its_files_but_not_the_staging_folder_and_comes_back(project, tmp_path):
    """./shelf output FOLDER: the generated files (and the trash) move there, the local staging folder stays (new files
    wait there while the drive is away), the folder gets a marker whose id goes in .env with where the API and the
    editor see it; off moves the files back. A folder that cannot be reached is not moved from."""
    p, sys, path = project
    (sys / "class" / "drm").mkdir(parents=True, exist_ok=True)
    shelf = lambda *a: _output_cmd(p, sys, path, *a)  # noqa: E731
    shelf()  # (the folders made)
    for rel in ("root/images/a.png", ".trash/20260101/b.png", ".staging/root/new.png"):
        (p / "output" / rel).parent.mkdir(parents=True, exist_ok=True)
        (p / "output" / rel).write_bytes(b"png")
    drive = tmp_path / "drive" / "shelf-output"
    drive.mkdir(parents=True)
    code, said, env = shelf(str(drive))
    assert code == 0 and f"The output folder is {drive}." in said and "2 files moved." in said, said
    assert (drive / "root/images/a.png").exists() and (drive / ".trash/20260101/b.png").exists()
    assert (p / "output/.staging/root/new.png").exists() and not (drive / ".staging").exists()  # stays on the local disk
    assert not (p / "output/root").exists()
    marker = (drive / ".comfyshelf-folder").read_text().strip()
    assert env["OUTPUT_DIR"] == str(drive) and env["OUTPUT_ID"] == marker and len(marker) == 16
    src, sub = env["OUTPUT_SOURCE"], env["OUTPUT_SUB"]
    assert str(drive) == (f"{src}/{sub}" if sub else src) and env["OUTPUT_SCAN"] == "/output-drive" + (f"/{sub}" if sub else "")
    assert shelf()[1].strip() == f"The output folder is {drive}."
    (drive / ".comfyshelf-folder").write_text("someone-else\n")  # (its drive away: another folder in its place)
    code, said, _ = shelf("off")
    assert code != 0 and "cannot be reached" in said and (drive / "root/images/a.png").exists()
    (drive / ".comfyshelf-folder").write_text(marker + "\n")
    code, said, env = shelf("off")
    assert code == 0 and (p / "output/root/images/a.png").exists() and not (drive / "root").exists(), said
    assert env["OUTPUT_DIR"] == env["OUTPUT_ID"] == env["OUTPUT_SCAN"] == "" and not (drive / ".comfyshelf-folder").exists()


def test_no_case_inside_a_command_substitution():
    """A Mac's sh (bash 3.2) takes the ) of a case's pattern for the end of $( ), and does not read the file at all."""
    import re
    text = (ROOT / "shelf").read_text()
    depth, i, bad = [], 0, []
    code = re.sub(r"(?m)(^|\s)#.*$", "", text)
    for m in re.finditer(r"\$\(|\(|\)|\bcase\b [^\n]*? in\b", code):
        t = m.group()
        if t in ("$(", "("):
            depth.append(t)
        elif t == ")":
            if depth:
                depth.pop()
        elif "$(" in depth and "\n" in code[m.start():code.find("esac", m.start())]:
            bad.append(code[m.start():m.start() + 60])
        i += 1
    assert not bad, bad
