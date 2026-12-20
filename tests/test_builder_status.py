"""The builder's status (builder/builder.py): a failed build stops being reported once the engine was built since,
from the terminal (./shelf up, ./shelf update), which the builder does not run."""
from __future__ import annotations

import json
import subprocess
import urllib.request

import threading
from http.server import ThreadingHTTPServer

import pytest

from .test_shelf_token import ROOT, _load


@pytest.fixture
def b(monkeypatch, tmp_path):
    monkeypatch.setenv("ENGINE_CONFIG", str(tmp_path))
    monkeypatch.setenv("SHELF_TOKEN", "k3y")
    mod = _load("shelf_builder_status", ROOT / "builder/builder.py")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), mod.Handler)
    mod.LOCAL_HOSTS.add(f"127.0.0.1:{srv.server_address[1]}")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    mod.url = f"http://127.0.0.1:{srv.server_address[1]}"
    yield mod
    srv.shutdown()


def _status(url: str) -> dict:
    req = urllib.request.Request(url + "/status", headers={"X-Shelf-Token": "k3y"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def test_docker_times_are_read_to_the_second(b):
    assert abs(b.docker_time("2026-12-20T14:05:03.123456789Z\n") - 1797775503.123456789) < 1e-6
    assert b.docker_time("2026-12-20T15:05:03+01:00") == 1797775503
    assert b.docker_time("") is None and b.docker_time("Error: no such object") is None


def test_a_failed_build_is_over_once_the_engine_was_built_since(b, monkeypatch):
    b.state.update(task="build", ok=False, finished=1797775000.0)
    made = ["2026-12-20T13:00:00Z"]  # before the failure
    real = subprocess.run

    def run(cmd, *a, **k):
        if cmd[:2] == ["docker", "inspect"]:
            return subprocess.CompletedProcess(cmd, 0, made[0] + "\n", "")
        return real(cmd, *a, **k)
    monkeypatch.setattr(b.subprocess, "run", run)
    assert _status(b.url)["ok"] is False
    made[0] = "2026-12-20T15:00:00.5Z"  # recreated after it: built since
    assert _status(b.url)["ok"] is None
    b.state.update(task="remote")  # another task's failure stays said
    assert _status(b.url)["ok"] is False
