"""The key ComfyShelf's own services ask of each other (app/shelf_token.py): the engines, the builder and HADM
listen on this machine only, but any user or program on it reaches their ports."""
from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_app_sends_the_key_to_the_engine_and_the_builder(monkeypatch):
    from app import comfy, manager, shelf_token
    seen = []

    class Answer:
        status = 200
        headers: dict = {}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"{}"

    def urlopen(req, timeout=None):
        seen.append(req.get_header(shelf_token.HEADER.capitalize()) if isinstance(req, urllib.request.Request) else None)
        return Answer()

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setenv("SHELF_TOKEN", "k3y")
    client = comfy.Client("http://127.0.0.1:1")
    client._req("GET", "/queue")
    client.get_raw("/history")
    client._user_call("POST", "/interrupt", "stop the job")
    manager._builder("GET", "/status")
    assert seen == ["k3y"] * 4
    monkeypatch.delenv("SHELF_TOKEN")  # none set (a ComfyUI of your own): nothing sent
    assert shelf_token.headers() == {}


def test_the_engine_asks_the_key_of_every_request_and_a_browser_keeps_it_in_a_cookie(monkeypatch):
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    key = _load("shelf_key", ROOT / "engine/comfyshelf_live/key.py")
    monkeypatch.setenv("SHELF_TOKEN", "k3y")

    async def run():
        app = web.Application()
        app.router.add_get("/system_stats", lambda r: web.json_response({"ok": True}))
        app.router.add_get("/", lambda r: web.Response(text="<html>ComfyUI</html>", content_type="text/html"))
        assert key.ask_the_key(type("PromptServer", (), {"app": app})())
        async with TestClient(TestServer(app)) as c:
            assert (await c.get("/system_stats")).status == 401
            assert (await c.get("/system_stats", headers={"X-Shelf-Token": "wrong"})).status == 401
            assert (await c.get("/system_stats", headers={"X-Shelf-Token": "k3y"})).status == 200
            r = await c.get("/?shelf_token=wrong", allow_redirects=False)
            assert r.status == 401
            r = await c.get("/?shelf_token=k3y&x=1", allow_redirects=False)  # the link ./shelf comfyui prints
            assert r.status == 302 and r.headers["Location"] == "/?x=1" and "HttpOnly" in r.headers["Set-Cookie"]
            assert (await c.get("/?x=1")).status == 200  # the cookie, from then on
            assert (await c.get("/system_stats")).status == 200
    asyncio.run(run())


def test_without_a_key_set_the_engine_asks_nothing(monkeypatch):
    key = _load("shelf_key", ROOT / "engine/comfyshelf_live/key.py")
    monkeypatch.delenv("SHELF_TOKEN", raising=False)
    assert key.ask_the_key(object()) is False


@pytest.fixture
def builder(monkeypatch, tmp_path):
    monkeypatch.setenv("ENGINE_CONFIG", str(tmp_path))
    monkeypatch.setenv("SHELF_TOKEN", "k3y")
    monkeypatch.setenv("PORT", "0")
    sys.modules.pop("shelf_builder", None)
    b = _load("shelf_builder", ROOT / "builder/builder.py")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), b.Handler)
    b.LOCAL_HOSTS.add(f"127.0.0.1:{srv.server_address[1]}")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_the_builder_answers_only_with_the_key(builder):
    def status(method: str, headers: dict) -> int:
        req = urllib.request.Request(builder + "/status", method=method, headers=headers, data=b"{}" if method == "POST" else None)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            assert json.loads(e.read())["error"] == "Only the app talks to the builder."
            return e.code
    assert status("GET", {}) == 401
    assert status("GET", {"X-Shelf-Token": "wrong"}) == 401
    assert status("POST", {}) == 401
    assert status("GET", {"X-Shelf-Token": "k3y"}) == 200
    assert status("GET", {"X-Shelf-Token": "k3y", "Origin": "https://example.com"}) == 403  # a web page: still refused
