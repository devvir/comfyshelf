"""Other ComfyShelf servers on this network, found for the import (app/importing/nearby.py)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.importing import nearby


class _Shelf(BaseHTTPRequestHandler):
    body = {"protected": True, "level": "lan", "signed_in": False}

    def do_GET(self):
        data = json.dumps(self.body if self.path == "/api/access" else {}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class _Other(_Shelf):
    body = {"hello": "world"}


@pytest.fixture
def servers():
    made = [ThreadingHTTPServer(("127.0.0.1", 0), h) for h in (_Shelf, _Other)]
    for s in made:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    yield [s.server_address[1] for s in made]
    for s in made:
        s.shutdown()


def test_a_comfyshelf_on_the_network_is_found_and_other_servers_and_this_one_are_not(servers, monkeypatch):
    shelf, other = servers
    monkeypatch.setattr(nearby, "own_ip", lambda: "127.0.0.5")  # this network: 127.0.0.0/24, where the servers listen
    monkeypatch.setenv("WEB_PORT", str(shelf))
    monkeypatch.setattr(nearby, "ports", lambda: [shelf, other])
    assert nearby.find() == [{"address": f"http://127.0.0.1:{shelf}", "name": nearby.find()[0]["name"]}]
    monkeypatch.setattr(nearby, "install_id", lambda: "me")
    monkeypatch.setattr(_Shelf, "body", {**_Shelf.body, "install": "me"})  # the one found is this install: left out
    assert nearby.find() == []


def test_off_a_private_network_nothing_is_tried(monkeypatch):
    monkeypatch.setattr(nearby, "own_ip", lambda: "8.8.8.8")
    monkeypatch.setattr(nearby, "_accepts", lambda *a: pytest.fail("an address was tried"))
    assert nearby.find() == []
