"""./comfyshelf finds the machine's GPU and builds the engine for it: a made-up /sys (SYS_ROOT) and a stand-in
docker, in a copy of the project."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def project(tmp_path):
    p = tmp_path / "shelf"
    p.mkdir()
    for f in ("comfyshelf", ".env.example", "docker-compose.yml"):
        shutil.copy(ROOT / f, p / f)
    shutil.copytree(ROOT / "engine", p / "engine")
    models = tmp_path / "models"
    models.mkdir()
    env = (ROOT / ".env.example").read_text().replace("MODELS_DIR=/home/you/ComfyUI/models", f"MODELS_DIR={models}")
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


def run(project, **env):
    p, sys, path = project
    out = subprocess.run(["sh", "comfyshelf", "hardware"], cwd=p, env={**os.environ, "PATH": path, "SYS_ROOT": str(sys), **env},
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    vals = dict(line.split("=", 1) for line in (p / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
    return out.stdout + out.stderr, vals, (p / "compose.hardware.yml").read_text()


def test_no_gpu_runs_on_the_cpu(project):
    (project[1] / "class" / "drm").mkdir(parents=True)
    said, env, compose = run(project)
    assert (env["HW_USED"], env["TORCH"], env["HW_ARGS"], env["ENGINE_BASE"]) == ("cpu", "cpu", "--cpu", "python:3.12-slim")
    assert "--cpu" not in env["COMFY_ARGS"] and env["COMPOSE_FILE"] == "docker-compose.yml:compose.hardware.yml"
    assert "engine:\n    {}" in compose and "the CPU" in said


def test_two_intel_arc_cards_build_the_engine_for_intel(project):
    gpu(project[1], "card0", "0x8086", "0xe223")
    gpu(project[1], "card1", "0x8086", "0xe223")
    said, env, compose = run(project)
    assert (env["HW_USED"], env["TORCH"], env["HW_ARGS"]) == ("intel", "xpu", "")
    assert env["ENGINE_BASE"].startswith("intel/compute-runtime:") and "/dev/dri:/dev/dri" in compose
    assert "Intel GPU" in said
    again, _, _ = run(project)  # nothing changed: nothing to say
    assert "Looking" not in again


def test_an_old_intel_igpu_or_nvidia_without_dockers_toolkit_is_the_cpu(project):
    gpu(project[1], "card0", "0x8086", "0x9a49")  # Iris Xe (11th gen): no PyTorch for it
    assert run(project)[1]["HW_USED"] == "cpu"
    gpu(project[1], "card1", "0x10de", "0x2684")  # a new card: looked at again
    said, env, _ = run(project)
    assert env["HW_USED"] == "cpu" and "NVIDIA Container Toolkit" in said
    said, env, compose = run(project, NVIDIA_DOCKER="1")
    assert (env["HW_USED"], env["TORCH"]) == ("nvidia", "cu128") and "driver: nvidia" in compose


def test_a_hardware_set_in_env_is_kept(project):
    p = project[0]
    (p / ".env").write_text((p / ".env").read_text().replace("HARDWARE=auto", "HARDWARE=cpu"))
    gpu(project[1], "card0", "0x8086", "0xe223")
    assert run(project)[1]["HW_USED"] == "cpu"
