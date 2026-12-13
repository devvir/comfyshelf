"""./shelf, the launcher: what it writes for this machine's hardware (compose.hardware.yml, .env). Docker itself is
stood in for: nothing is built or started."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent


@pytest.fixture
def copy(tmp_path):
    """The launcher in a folder of its own, with a docker that does nothing."""
    for f in ("shelf", ".env.example", "docker-compose.yml"):
        shutil.copy(ROOT / f, tmp_path / f)
    (tmp_path / "engine").mkdir()
    for f in ("comfyui.txt", "custom_nodes.txt", "retired.txt"):
        shutil.copy(ROOT / "engine" / f, tmp_path / "engine" / f)
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "docker").write_text("#!/bin/sh\nexit 0\n")
    (fake / "docker").chmod(0o755)

    def run(*args, **env):
        e = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}"}
        if env:
            lines = (tmp_path / ".env").read_text().splitlines() if (tmp_path / ".env").exists() else (tmp_path / ".env.example").read_text().splitlines()
            lines = [l for l in lines if l.split("=")[0] not in env] + [f"{k}={v}" for k, v in env.items()]
            (tmp_path / ".env").write_text("\n".join(lines) + "\n")
        r = subprocess.run(["./shelf", *args], cwd=tmp_path, env=e, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr + r.stdout
        return yaml.safe_load((tmp_path / "compose.hardware.yml").read_text())
    return run


def test_one_engine_unless_more_are_asked_for(copy):
    made = copy("hardware", HARDWARE="cpu")
    assert list(made["services"]) == ["engine"]


def test_several_engines_each_in_its_own_container_on_its_own_port(copy):
    made = copy("hardware", HARDWARE="cpu", ENGINES="3")["services"]
    assert list(made) == ["engine", "engine-2", "engine-3", "api"]
    ports = [made[f"engine-{i}"]["environment"]["PORT"] for i in (2, 3)]
    assert ports == ["8289", "8291"]  # 8290 is HADM's
    assert all(made[f"engine-{i}"]["extends"] == {"file": "docker-compose.yml", "service": "engine"} for i in (2, 3))
    assert {made[f"engine-{i}"]["container_name"] for i in (2, 3)} == {"comfyshelf-engine-2", "comfyshelf-engine-3"}
    assert made["api"]["environment"]["ENGINE_URLS"] == "http://127.0.0.1:8288,http://127.0.0.1:8289,http://127.0.0.1:8291"
    # asked for one again: the file is made again without them
    assert list(copy("hardware", HARDWARE="cpu", ENGINES="1")["services"]) == ["engine"]
