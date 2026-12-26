"""A language model server (app/prompting/servers.py): Ollama, or one that answers as OpenAI's API does, writes in the
place of the engine, beside the queue."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app import comfy, db, prefs, prompting
from app.prompting import servers


class Stand(ThreadingHTTPServer):
    """A server that lists two models and writes three words, slowly when told."""
    ollama, slow, error = True, False, None

    def __init__(self):
        self.asked, self.closed = [], threading.Event()
        super().__init__(("127.0.0.1", 0), Handler)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, d):
        b = json.dumps(d).encode()
        self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/tags" and self.server.ollama:
            return self._json(200, {"models": [{"name": "qwen3:8b", "details": {"family": "qwen3"}}, {"name": "gemma4:latest"}, {"name": "nomic-embed-text:latest"}]})
        if self.path == "/v1/models" and not self.server.ollama:
            return self._json(200, {"data": [{"id": "mistral"}, {"id": "text-embedding-3"}]})
        self._json(404, {"error": "no"})

    def do_POST(self):
        self.server.asked.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"]))), self.headers.get("Authorization")))
        if self.server.error:
            return self._json(404, {"error": self.server.error})
        self.send_response(200); self.end_headers()
        try:
            for w in ["Two ", "teachers ", "meet."] if not self.server.slow else ["word "] * 200:
                line = {"message": {"content": w}} if self.path == "/api/chat" else {"choices": [{"delta": {"content": w}}]}
                self.wfile.write(((("" if self.path == "/api/chat" else "data: ") + json.dumps(line)) + "\n").encode())
                self.wfile.flush()
                if self.server.slow:
                    time.sleep(0.02)
            if self.path != "/api/chat":
                self.wfile.write(b"data: [DONE]\n")
        except OSError:
            self.server.closed.set()


@pytest.fixture
def server():
    from app import context
    db.init(context.settings.db_path)
    s = Stand()
    threading.Thread(target=s.serve_forever, daemon=True).start()
    prefs.put("new_task.writing.server", f"http://127.0.0.1:{s.server_address[1]}")
    servers._listed.clear()
    yield s
    s.shutdown(); s.server_close()
    prefs.put("new_task.writing.server", ""); prefs.put("new_task.writing.key", "")
    servers._listed.clear()


def _done(rid, state="done"):
    for _ in range(400):
        got = prompting.get(db.connect(), 0, rid)
        if got["state"] != "waiting":
            assert got["state"] == state, got
            return got
        time.sleep(0.01)
    raise AssertionError("still waiting")


def _ask(file, text="A story."):
    return prompting.submit(db.connect(), 0, text, prompting.Style("movie", "movie", (), "", "Write scenes."), model=(file, servers.TYPE), max_tokens=900)


def test_ollamas_models_are_offered_and_one_writes_beside_the_queue(server):
    assert [m["label"] for m in servers.models()] == ["qwen3:8b", "gemma4"]  # not the one that only embeds
    before = db.connect().execute("SELECT COUNT(*) FROM queue").fetchone()[0]
    got = _ask("ollama:qwen3:8b", "x" * 30000)
    assert _done(got["id"])["result"] == "Two teachers meet."
    path, body, _ = server.asked[0]
    assert path == "/api/chat" and body["model"] == "qwen3:8b" and body["think"] is False
    assert body["options"]["num_ctx"] > 10000  # room for the whole story: Ollama's own would cut it
    assert db.connect().execute("SELECT COUNT(*) FROM queue").fetchone()[0] == before


def test_a_server_like_openais_writes_too_with_its_key(server):
    server.ollama = False
    prefs.put("new_task.writing.key", "abc")
    assert [m["file"] for m in servers.models()] == ["openai:mistral"]
    assert _done(_ask("openai:mistral")["id"])["result"] == "Two teachers meet."
    assert server.asked[0][0] == "/v1/chat/completions" and server.asked[0][2] == "Bearer abc"


def test_stopping_closes_the_connection(server):
    server.slow = True
    rid = _ask("ollama:gemma4")["id"]
    for _ in range(200):
        if server.asked:
            break
        time.sleep(0.01)
    assert servers.stop(rid)
    assert _done(rid, "failed")["error"] == "The rewrite was cancelled."
    assert server.closed.wait(5) and not servers.stop(rid)


def test_what_went_wrong_is_said(server):
    server.error = "model 'x' not found"
    assert _done(_ask("ollama:x")["id"], "failed")["error"] == "The language model server answered: model 'x' not found"
    prefs.put("new_task.writing.server", "http://127.0.0.1:9")
    servers._listed.clear()
    assert servers.models() == []
    assert "not answering" in _done(_ask("ollama:x")["id"], "failed")["error"]


def test_one_left_by_a_restart_has_failed(server):
    c = db.connect()
    c.execute("INSERT INTO prompt_rewrites (profile, source, style, state, at) VALUES (0, 'x', 'y', 'waiting', ?)", (time.time() - 60,))
    c.commit()
    rid = c.execute("SELECT MAX(id) FROM prompt_rewrites").fetchone()[0]
    assert prompting.get(c, 0, rid)["error"] == servers.LOST


def test_a_file_only_nvidia_cards_read_fast_comes_last_on_another(server):
    have = [prompting.VISION[1][0], prompting.MODEL]
    assert [m["slow"] for m in prompting.writers(have)] == [False] * 4
    on_arc = prompting.writers(have, nvidia=False)
    assert on_arc[0]["type"] == servers.TYPE and on_arc[-1]["slow"] and "slow on this card" in on_arc[-1]["label"]


def test_which_card_the_engine_has(monkeypatch):
    class C:
        def __init__(self, name): self.name = name
        def get(self, *a, **k): return {"devices": [{"name": self.name}] if self.name else []}
    assert comfy.on_nvidia(C("cuda:0 NVIDIA GeForce RTX 4090")) and comfy.on_nvidia(C(None))
    assert not comfy.on_nvidia(C("xpu:0 Intel(R) Arc(TM) Pro B70"))


def test_a_language_model_at_work_says_how_much_it_wrote_and_no_share():
    """It counts up to the most it may write, and is done long before."""
    from app import live
    g = {"1": {"class_type": "TextGenerate", "inputs": {}}, "2": {"class_type": "KSampler", "inputs": {}}}
    t = live.counted(g, {"node": "1", "value": 494, "max": 3206, "left": 900})
    assert t["max"] == 0 and t["left"] is None and t["stage"] == "Writing · 494 tokens"
    assert live.counted(g, {"node": "2", "value": 4, "max": 20})["max"] == 20
