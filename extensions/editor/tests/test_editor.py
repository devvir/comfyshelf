"""The video editor reached through the API (server.py), with a stand-in for the editor that records what it
is sent: each space edits its own projects, with its own media only, and an export is filed into its space."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TMP


@pytest.fixture
def editor(monkeypatch):
    seen = []

    class Editor(BaseHTTPRequestHandler):
        def _answer(self):
            n = int(self.headers.get("content-length") or 0)
            seen.append({"method": self.command, "path": self.path, "space": self.headers.get("x-reel-space"),
                         "body": json.loads(self.rfile.read(n)) if n else None})
            if self.path == "/v1/events":
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                self.wfile.write(b"event: job\ndata: {}\n\n")
                if self.headers.get("x-reel-space") == "7":  # a stream that stays open, with nothing more to say
                    self.connection.settimeout(20)
                    try:
                        self.connection.recv(1)
                    except OSError:
                        pass
                return
            self.send_response(200 if "missing" not in self.path else 404)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True}).encode())

        do_GET = do_POST = do_DELETE = _answer

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Editor)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("EDITOR_URL", f"http://127.0.0.1:{srv.server_address[1]}")
    yield seen
    srv.shutdown()


def test_each_space_edits_its_own_projects_with_its_own_media(editor):
    import app.web as web
    from app import db
    with TestClient(web.app) as client:
        c = db.connect()
        root = TMP / "images"
        c.execute("INSERT INTO profiles (slug, name, owner, created_at) VALUES ('editor-other', 'Other', NULL, 0)")
        other = c.execute("SELECT id FROM profiles WHERE slug = 'editor-other'").fetchone()["id"]
        c.execute("INSERT INTO images (sha256, size, mtime_ns, path, profile) VALUES ('ed1', 1, 1, ?, 0)", (str(root / "trip" / "a.mp4"),))
        c.execute("INSERT INTO images (sha256, size, mtime_ns, path, profile) VALUES ('ed2', 1, 1, ?, ?)", (str(root / "editor-other" / "b.mp4"), other))
        c.commit()
        try:
            mine, theirs = (c.execute("SELECT id FROM images WHERE sha256 = ?", (s,)).fetchone()["id"] for s in ("ed1", "ed2"))
            assert client.get("/api/x/editor/media", params={"ids": f"{mine},{theirs}"}).json() == {str(mine): "output:trip/a.mp4"}

            assert client.post("/api/x/editor/v1/projects", json={"name": "Trip", "sources": ["output:trip/a.mp4"]}).json() == {"ok": True}
            assert editor[-1] == {"method": "POST", "path": "/v1/projects", "space": "0", "body": {"name": "Trip", "sources": ["output:trip/a.mp4"]}}
            refused = [client.post("/api/x/editor/v1/projects", json={"sources": ["output:editor-other/b.mp4"]}),
                       client.post("/api/x/editor/v1/projects/p/edits", json={"edits": [{"edit": "insert", "media": "output:../secret.mp4"}]}),
                       client.get("/api/x/editor/v1/media/facts", params={"id": "output:editor-other/b.mp4"})]
            assert [r.status_code for r in refused] == [404, 404, 404] and len(editor) == 1

            client.post("/api/x/editor/v1/projects/p/export", json={"name": "Cut", "folder": "elsewhere"})
            slug = c.execute("SELECT slug FROM profiles WHERE id = 0").fetchone()["slug"]
            assert editor[-1]["body"] == {"name": "Cut", "folder": f".staging/{slug}"}  # whatever the page asked
            client.post("/api/x/editor/v1/projects/p/frames", json={"at": 12})
            assert editor[-1]["body"] == {"at": 12, "folder": f".staging/{slug}"}

            assert client.get("/api/x/editor/v1/projects/missing").status_code == 404
            assert client.get("/api/x/editor/v1/events").text == "event: job\ndata: {}\n\n"
        finally:
            c.execute("DELETE FROM images WHERE sha256 IN ('ed1', 'ed2')")
            c.execute("DELETE FROM profiles WHERE slug = 'editor-other'")
            c.commit()


def test_without_the_editor_running_the_page_is_told(monkeypatch):
    import app.web as web
    monkeypatch.setenv("EDITOR_URL", "http://127.0.0.1:9")
    with TestClient(web.app) as client:
        r = client.get("/api/x/editor/v1/projects")
    assert r.status_code == 503 and "not running" in r.json()["detail"]


def test_a_closed_event_stream_leaves_no_thread_waiting(editor, monkeypatch):
    """Each time a project was closed, the thread that waited for the editor's next event stayed; soon none was left,
    and whatever was asked of the editor waited for ever."""
    import asyncio
    from types import SimpleNamespace

    from app import extensions, services
    route = next(e for e in extensions.every() if e.id == "editor").code
    monkeypatch.setattr(route, "spaces", SimpleNamespace(current=lambda: 7))
    monkeypatch.setattr(services, "WAITING", services.ThreadPoolExecutor(2, "few"))

    class Asked:
        method, headers, url = "GET", {}, SimpleNamespace(query="")

        async def body(self):
            return b""

    async def go():
        for _ in range(6):  # three times the threads there are
            stream = (await asyncio.wait_for(route.editor("events", Asked()), 5)).body_iterator
            assert b"event: job" in await asyncio.wait_for(anext(stream), 5)
            waiting = asyncio.ensure_future(anext(stream))  # the page listens, and closes it
            await asyncio.sleep(0.05)
            waiting.cancel()
            with pytest.raises(asyncio.CancelledError):
                await waiting
    asyncio.run(go())


def test_a_sound_is_passed_on_as_it_is_and_another_spaces_is_refused(editor):
    import app.web as web
    with TestClient(web.app) as client:
        editor.clear()
        assert client.post("/api/x/editor/v1/projects/p/edits", json={"edits": [{"edit": "insert", "media": "sounds:7/song.mp3"}]}).status_code == 404
        assert client.request("DELETE", "/api/x/editor/v1/sounds", params={"id": "sounds:7/song.mp3"}).status_code == 404 and editor == []
        assert client.post("/api/x/editor/v1/projects/p/edits", json={"edits": [{"edit": "insert", "media": "sounds:0/song.mp3"}]}).status_code == 200
        assert client.post("/api/x/editor/v1/sounds?name=a.mp3", content=b'"sound"', headers={"content-type": "audio/mpeg"}).status_code == 200
        assert editor[-1]["path"] == "/v1/sounds?name=a.mp3" and editor[-1]["body"] == "sound"
