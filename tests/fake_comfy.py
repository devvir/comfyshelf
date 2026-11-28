"""A stand-in for ComfyUI's HTTP API, for tests and demos.

Accepts jobs on POST /prompt, "runs" them one by one (writes a PNG with the graph embedded, as
SaveImage does) into an output folder, and serves /queue, /history, /object_info and bleh's
/bleh/last_preview.

  python -m tests.fake_comfy OUTPUT_DIR [PORT]
"""
from __future__ import annotations

import io
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image
from PIL.PngImagePlugin import PngInfo

OPTIONS = {
    "CheckpointLoaderSimple": {"ckpt_name": ["juggernautXL_ragnarok.safetensors", "cyberrealisticXL_v60.safetensors", "sdxl_base.safetensors"]},
    "KSampler": {"sampler_name": ["euler", "euler_ancestral", "dpmpp_2m", "dpmpp_2m_sde", "lcm"],
                 "scheduler": ["normal", "karras", "exponential", "sgm_uniform", "simple"]},
    "LoraLoaderModelOnly": {"lora_name": ["dmd2_sdxl_4step_lora_fp16.safetensors", "detail_tweaker.safetensors"]},
}


class FakeComfy:
    def __init__(self, out_dir: Path, run_seconds: float = 0.3, preview: bool = True):
        self.out = Path(out_dir)
        self.run_seconds = run_seconds
        self.preview_enabled = preview
        self.pending: list[tuple[str, dict]] = []
        self.running: tuple[str, dict] | None = None
        self.history: dict[str, dict] = {}
        self.received: list[dict] = []
        self.reject = None  # set to an error dict to make /prompt fail
        self.preview: bytes | None = None
        self.lock = threading.Lock()
        self.counter = 0
        self.interrupted: set[str] = set()
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        while True:
            with self.lock:
                if self.running is None and self.pending:
                    self.running = self.pending.pop(0)
            if self.running is None:
                time.sleep(0.05)
                continue
            pid, graph = self.running
            seed = next((n["inputs"].get("seed", n["inputs"].get("noise_seed")) for n in graph.values()
                         if n.get("class_type", "").startswith("KSampler")), 0)
            col = (int(seed) * 2654435761) % (1 << 24)
            im = Image.new("RGB", (224, 288), ((col >> 16) & 255, (col >> 8) & 255, col & 255))
            buf = io.BytesIO()
            im.resize((112, 144)).save(buf, "WEBP")
            self.preview = buf.getvalue()
            t0 = time.time()
            while time.time() - t0 < self.run_seconds and pid not in self.interrupted:
                time.sleep(0.02)
            if pid in self.interrupted:  # like ComfyUI: an interrupted task ends in the history with an error
                with self.lock:
                    self.history[pid] = {"prompt": [0, pid, graph, {}, []], "outputs": {},
                                         "status": {"status_str": "error", "completed": False, "messages": [["execution_interrupted", {"prompt_id": pid}]]}}
                    self.running = None
                continue
            self.counter += 1
            info = PngInfo()
            info.add_text("prompt", json.dumps(graph))
            self.out.mkdir(parents=True, exist_ok=True)
            im.save(self.out / f"ComfyUI_fake_{self.counter:05d}_.png", pnginfo=info)
            with self.lock:
                self.history[pid] = {"prompt": [0, pid, graph, {}, []], "outputs": {}, "status": {"status_str": "success", "completed": True, "messages": []}}
                self.running = None

    def handler(self):
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code, obj):
                b = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                p = self.path.split("?")[0]
                if p.startswith("/object_info/"):
                    node = p.rsplit("/", 1)[1]
                    req = {k: [v, {}] for k, v in OPTIONS.get(node, {}).items()}
                    return self._json(200, {node: {"input": {"required": req}}} if node in OPTIONS else {})
                if p == "/queue":
                    with fake.lock:
                        run = [[0, fake.running[0], fake.running[1], {}, []]] if fake.running else []
                        pend = [[i + 1, pid, g, {}, []] for i, (pid, g) in enumerate(fake.pending)]
                    return self._json(200, {"queue_running": run, "queue_pending": pend})
                if p.startswith("/history/"):
                    pid = p.rsplit("/", 1)[1]
                    h = fake.history.get(pid)
                    return self._json(200, {pid: h} if h else {})
                if p == "/bleh/last_preview.html":
                    return self._json(200, {}) if fake.preview_enabled else self._json(404, {})
                if p == "/bleh/last_preview":
                    if not fake.preview_enabled or fake.preview is None:
                        return self._json(404, {})
                    self.send_response(200)
                    self.send_header("content-type", "image/webp")
                    self.send_header("x-bleh-animation-duration", "1000")
                    self.end_headers()
                    self.wfile.write(fake.preview)
                    return
                self._json(404, {"error": "not found"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
                if self.path == "/interrupt":
                    with fake.lock:
                        if fake.running and fake.running[0] == body.get("prompt_id"):
                            fake.interrupted.add(fake.running[0])
                    return self._json(200, {})
                if self.path != "/prompt":
                    return self._json(404, {})
                if fake.reject:
                    return self._json(400, fake.reject)
                pid = str(uuid.uuid4())
                fake.received.append(body["prompt"])
                with fake.lock:  # like ComfyUI: "front" jobs go ahead of everything waiting
                    if body.get("front"):
                        fake.pending.insert(0, (pid, body["prompt"]))
                    else:
                        fake.pending.append((pid, body["prompt"]))
                self._json(200, {"prompt_id": pid, "number": len(fake.received), "node_errors": {}})

        return H

    def serve(self, port: int = 0) -> ThreadingHTTPServer:
        srv = ThreadingHTTPServer(("127.0.0.1", port), self.handler())
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv


if __name__ == "__main__":
    import sys
    fc = FakeComfy(Path(sys.argv[1]), run_seconds=float(sys.argv[3]) if len(sys.argv) > 3 else 2.0)
    s = fc.serve(int(sys.argv[2]) if len(sys.argv) > 2 else 8188)
    print("fake ComfyUI on", s.server_address)
    while True:
        time.sleep(3600)
