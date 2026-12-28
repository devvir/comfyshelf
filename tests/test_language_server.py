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
    db._local.__dict__.clear()  # (another test's database, still open here: the writer's own thread opens the app's)
    db.init(context.settings.db_path)
    s = Stand()
    threading.Thread(target=s.serve_forever, daemon=True).start()
    prefs.put("comfy.writing.server", f"http://127.0.0.1:{s.server_address[1]}")
    servers._listed.clear()
    yield s
    s.shutdown(); s.server_close()
    prefs.put("comfy.writing.server", ""); prefs.put("comfy.writing.key", "")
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
    prefs.put("comfy.writing.key", "abc")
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
    prefs.put("comfy.writing.server", "http://127.0.0.1:9")
    servers._listed.clear()
    assert servers.models() == []
    assert "not answering" in _done(_ask("ollama:x")["id"], "failed")["error"]


def test_minimax_h3s_text_encoder_is_not_offered_as_it_cannot_write(server):
    """Its file ends at the 50th of 64 layers: it writes commas for ever."""
    h3 = "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
    assert h3 not in [m["file"] for m in prompting.writers([h3])] and prompting.vision_model([h3]) is None


def test_a_model_that_only_repeats_itself_is_stopped(server):
    from app.prompting import peek
    server.slow = True  # "word " for ever
    rid = _ask("ollama:gemma4")["id"]
    assert _done(rid, "failed")["error"] == peek.REPEATS
    assert not peek.repeats("SCENE 1\n" + "-" * 80 + "\nAna walks in.") and not peek.repeats("She laughs. " * 8)
    assert peek.repeats(", " * 300) and peek.repeats("A script.\n" + "SHOT: She turns to the door and laughs.\n" * 30)


def test_one_left_by_a_restart_has_failed(server):
    c = db.connect()
    c.execute("INSERT INTO prompt_rewrites (profile, source, style, state, at) VALUES (0, 'x', 'y', 'waiting', ?)", (time.time() - 60,))
    c.commit()
    rid = c.execute("SELECT MAX(id) FROM prompt_rewrites").fetchone()[0]
    assert prompting.get(c, 0, rid)["error"] == servers.LOST


def test_a_file_only_nvidia_cards_read_fast_comes_last_on_another(server):
    have = [prompting.VISION[0][0], prompting.MODEL]
    assert [m["slow"] for m in prompting.writers(have)] == [False] * 4
    none = [m for m in prompting.writers([], nvidia=False) if m["url"]]
    assert none and not any(m["slow"] or "fp4" in m["file"] or m["file"] not in m["url"] for m in none)  # what is offered to download is one it reads fast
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


def test_what_is_written_is_shown_as_it_is_written(server):
    """By a server, and by the engine, which sends its text so far as a message of its own."""
    from app import context, events
    seen = []
    events.on("prompt.progress")(seen.append)
    rid = _ask("ollama:gemma4")["id"]
    _done(rid)
    assert seen[0].data == {"id": rid, "tokens": 1, "text": "Two "}
    c = db.connect()
    c.execute("INSERT INTO prompt_rewrites (profile, source, style, state, job, at) VALUES (0, 'x', 'y', 'waiting', 'j-peek', ?)", (time.time(),))
    c.commit()
    m = context.Monitor("http://127.0.0.1:9", "comfyshelf-x")
    node = b"2"
    said = lambda text: (3).to_bytes(4, "big") + len(node).to_bytes(4, "big") + node + text.encode()
    for job in ("j-peek", "j-other"):  # (another job's text, a node that shows some, is nobody's rewrite)
        m._take({"type": "execution_start", "data": {"prompt_id": job}})
        m._take({"type": "progress", "data": {"prompt_id": job, "node": "2", "value": 7, "max": 900}})
        m._binary(said("SCENE: el pasillo, mañana"))
    for _ in range(200):  # (said beside the work that wrote it)
        if len(seen) > 1:
            break
        time.sleep(0.01)
    assert [e.data | {"id": 0} for e in seen[1:]] == [{"id": 0, "tokens": 7, "text": "SCENE: el pasillo, mañana"}]


def test_on_docker_desktop_this_machine_is_the_computer(server, monkeypatch):
    monkeypatch.setenv("SHELF_DESKTOP", "1")
    prefs.put("comfy.writing.server", "http://localhost:11434/v1/")
    assert servers._where()[0] == "http://host.docker.internal:11434"


@pytest.fixture
def cloud(server):
    """The same stand as a service on the internet: its own address and key, offered only when root says so."""
    server.ollama = False
    at = f"http://127.0.0.1:{server.server_address[1]}/v1"
    prefs.put("comfy.writing.server", "")
    prefs.put("comfy.writing.cloud_server", at); prefs.put("comfy.writing.cloud_key", "sk-123"); prefs.put("comfy.writing.cloud_models", "big-one, small-one")
    servers._cloud.clear()
    yield server
    for k in ("cloud", "cloud_server", "cloud_key", "cloud_models"):
        prefs.put(f"comfy.writing.{k}", False if k == "cloud" else "")
    servers._cloud.clear()


def test_a_cloud_service_is_offered_only_when_root_says_so_and_says_that_the_text_leaves(cloud):
    assert servers.models() == []  # an address and a key are not enough: root has not offered it
    with pytest.raises(servers.ServerError):
        servers._open("/v1/models", cloud=True)  # and nothing is sent there meanwhile
    prefs.put("comfy.writing.cloud", True)
    got = servers.models()
    assert [m["file"] for m in got] == ["cloud:big-one", "cloud:small-one"] and all(m["cloud"] for m in got)
    assert got[0]["label"] == "big-one, cloud: your text leaves ComfyShelf"
    assert _done(_ask("cloud:big-one", "A story about Ana.")["id"])["result"] == "Two teachers meet."
    path, body, key = cloud.asked[0]
    assert path == "/v1/chat/completions" and key == "Bearer sk-123" and body["model"] == "big-one"
    # what goes is the instructions and the text, and nothing of who asked or of this machine
    assert set(body) == {"model", "messages", "stream", "max_tokens", "temperature", "top_p"}
    assert [m["role"] for m in body["messages"]] == ["system", "user"] and body["messages"][1]["content"] == "A story about Ana."
    # with no model named, those the service lists, read beside (nobody waits for the internet)
    prefs.put("comfy.writing.cloud_models", "")
    assert servers.cloud_models() == []
    for _ in range(300):
        if servers.cloud_models():
            break
        time.sleep(0.01)
    assert [m["file"] for m in servers.cloud_models()] == ["cloud:mistral"]


def test_the_prompt_helper_offers_the_writers_and_a_rewrite_is_written_by_the_one_chosen(cloud):
    from fastapi.testclient import TestClient

    from app import web
    prefs.put("comfy.writing.cloud", True)
    with TestClient(web.app) as c:
        assert [(w["file"], w["cloud"]) for w in c.get("/api/prompting").json()["writers"]] == [("cloud:big-one", True), ("cloud:small-one", True)]
        r = c.post("/api/prompting/rewrite", json={"text": "a red car", "writer": "cloud:small-one"})
        assert r.status_code == 200, r.text
        assert _done(r.json()["id"])["result"] == "Two teachers meet." and cloud.asked[-1][1]["model"] == "small-one"
        assert c.post("/api/prompting/rewrite", json={"text": "a red car", "writer": "cloud:not-offered"}).status_code == 422  # a name alone sends nothing
        assert c.post(f"/api/prompting/rewrite/{r.json()['id']}/stop").json() == {"ok": True}


def test_rewrites_asked_one_after_another_wait_in_that_order_under_the_name_given(tmp_path):
    """An extension asks for several at once (a movie's scenes). Each went to the front of the queue, so the last was
    written first, and all were called "Prompt helper"."""
    from app import jobqueue, users
    c = db.connect()
    style = prompting.split_style(2)
    one = prompting.submit(c, users.profile_id(), "scene one", style, task="Movie · Scene")
    two = prompting.submit(c, users.profile_id(), "scene two", style, task="Movie · Scene", after=one["job"])
    rows = {r["id"]: r for r in c.execute("SELECT id, position, task, state FROM queue WHERE id IN (?, ?)", (one["job"], two["job"]))}
    assert rows[one["job"]]["task"] == rows[two["job"]]["task"] == "Movie · Scene"
    assert rows[one["job"]]["state"] != jobqueue.JOB.WAITING or rows[one["job"]]["position"] < rows[two["job"]]["position"]
    c.execute("DELETE FROM queue WHERE id IN (?, ?)", (one["job"], two["job"]))
    c.commit()
