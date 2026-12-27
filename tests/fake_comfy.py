"""A stand-in for ComfyUI's HTTP API, for tests and demos.

Accepts jobs on POST /prompt, "runs" them one by one (writes a PNG with the graph embedded, as
SaveImage does) into an output folder, and serves /queue, /history, /object_info and bleh's
/bleh/last_preview. With serve_ws(), a websocket like ComfyUI's /ws: progress and previews go
only to the client id that queued the task.

  python -m tests.fake_comfy OUTPUT_DIR [PORT]
"""
from __future__ import annotations

import gzip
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
    "KSampler": {"sampler_name": ["euler", "euler_ancestral", "dpmpp_2m", "dpmpp_2m_sde", "lcm", "heun", "dpmpp_sde", "dpmpp_3m_sde", "ddim",
                                  "uni_pc", "res_multistep", "er_sde", "gradient_estimation"],
                 "scheduler": ["normal", "karras", "exponential", "sgm_uniform", "simple", "ddim_uniform", "beta", "linear_quadratic", "kl_optimal"]},
    "LoraLoaderModelOnly": {"lora_name": ["dmd2_sdxl_4step_lora_fp16.safetensors", "detail_tweaker.safetensors", "Chroma/Hyper-Chroma-low-step-LoRA.safetensors"]},
    "LoraLoader": {"lora_name": ["dmd2_sdxl_4step_lora_fp16.safetensors", "detail_tweaker.safetensors", "Chroma/Hyper-Chroma-low-step-LoRA.safetensors"]},
    "UNETLoader": {"unet_name": ["Chroma/Chroma1-HD.safetensors", "ZImage/z_image_turbo_bf16.safetensors", "Flux/flux1-krea-dev.safetensors"]},
    "CLIPLoader": {"clip_name": ["t5xxl_fp8_e4m3fn_scaled.safetensors", "qwen_3_4b.safetensors"]},
    "DualCLIPLoader": {"clip_name1": ["clip_l.safetensors", "t5xxl_fp8_e4m3fn_scaled.safetensors"], "clip_name2": ["clip_l.safetensors", "t5xxl_fp8_e4m3fn_scaled.safetensors"]},
    "VAELoader": {"vae_name": ["ae.safetensors", "sdxl_vae.safetensors"]},
}
# Impact Pack's FaceDetailer, in short: links, a few settings with defaults, a list, a text
FACE_DETAILER = {"image": ["IMAGE"], "model": ["MODEL"], "clip": ["CLIP"], "vae": ["VAE"], "positive": ["CONDITIONING"],
                 "negative": ["CONDITIONING"], "bbox_detector": ["BBOX_DETECTOR"], "guide_size": ["FLOAT", {"default": 512}],
                 "max_size": ["FLOAT", {"default": 1024}], "seed": ["INT", {"default": 0}], "steps": ["INT", {"default": 20}],
                 "cfg": ["FLOAT", {"default": 8.0}], "sampler_name": [["euler", "lcm"]], "scheduler": [["simple", "karras"]],
                 "denoise": ["FLOAT", {"default": 0.5}], "sam_detection_hint": [["center-1", "none"]],
                 "wildcard": ["STRING", {"multiline": True}], "cycle": ["INT", {"default": 1}]}


# node definitions as ComfyUI gives them: the engine's own (CI's log: ComfyUI and the packs it ships with), else
# derived (tests/make_object_info.py: the other packs the test images use); with the files and lists of this ComfyUI
REAL = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "engine_object_info.json.gz").read_bytes()))
DEFS = json.loads((Path(__file__).parent / "fixtures" / "object_info.json").read_text())
_WRITTEN: dict[str, str] = {}  # the definitions no test changes, as JSON
SAMPLING_LISTS = {"KSampler": ("sampler_name", "scheduler"), "KSamplerAdvanced": ("sampler_name", "scheduler"), "FaceDetailer": ("sampler_name", "scheduler"),
                  "KSamplerSelect": ("sampler_name",), "BasicScheduler": ("scheduler",)}


class FakeComfy:
    def __init__(self, out_dir: Path, run_seconds: float = 0.3, preview: bool = True):
        self.out = Path(out_dir)
        self.run_seconds = run_seconds
        self.preview_enabled = preview
        self.extra_of: dict[str, dict] = {}  # extra_data, kept in the history like ComfyUI
        self.last_system = ""  # the system prompt of the last text generated (the prompt helper's instructions and examples)
        self.installed: dict[str, dict] = {}  # node definitions a pack brought (the Manager's tests install one)
        self.saves_nothing = False  # the engine says a job succeeded, and its Save Image saved no file
        self.pending: list[tuple[float, str, dict, dict]] = []  # (number, id, graph, extra_data), like ComfyUI's heap: unsorted
        self.running: tuple[str, dict] | None = None
        self.paused = False  # hold the queue (tests that move jobs)
        self.number = 0
        self.manager = False  # act as the Queue Manager extension: pending jobs only on /queue_manager/*
        self.db_id = 0
        self.history: dict[str, dict] = {}
        self.received: list[dict] = []
        self.impact = True  # Impact Pack and Subpack installed, with a face detector
        self.inspect_nodes = True  # ComfyShelf's checkers (engine/comfyshelf_inspect) in the engine
        self.devices: list[dict] = []  # /system_stats' devices: none, a processor (a test gives it a GPU)
        # what each checker answers (Inspect): a vision model's words, the people, hands and faces counted
        self.inspect_answers: dict[str, dict] = {
            "counts": {"people": 1, "hands": 2, "faces": 1, "boxes": {}},
            "magicassessor": {"text": "<think>The hand on the left has six fingers.</think>\\boxed{{'Whether Normal': False, 'Type of Abnormality': "
                                      "{'L2: Abnormal Human Anatomy': ['L3: Hand Structure Deformity']}}}"},
            "vision": {"text": '{"flawed": false, "flaws": [], "why": "Nothing looks wrong."}'},
            "hadm": {"boxes": {"local": [{"label": "hand", "score": 0.91, "box": [10, 20, 40, 60]}], "global": []}}}
        self.upscalers = ["4x-UltraSharp.safetensors"]
        self.uploads: dict[str, bytes] = {}  # ComfyUI's input folder
        self.user: dict[str, object] = {}     # ComfyUI's user folder (user/default): path -> JSON
        self.reject = None  # set to an error dict to make /prompt fail
        self.preview: bytes | None = None
        self.lock = threading.Lock()
        self.counter = 0
        self.interrupted: set[str] = set()
        self.starts = 0  # how often it was started again (restart)
        self.state: dict | None = None  # /comfyshelf/state's answer (the card's memory, what is loaded)
        self.fails: str = ""  # every job fails with this error ("Allocation on device failed: out of memory")
        self.client_of: dict[str, str] = {}   # prompt_id -> client_id it was queued with
        self.sockets: dict[str, object] = {}  # client_id -> websocket connection
        threading.Thread(target=self._work, daemon=True).start()

    def restart(self):
        """The engine started again: what it ran, what waited in it and its history are gone, and nothing says so."""
        with self.lock:
            self.starts += 1
            self.running, self.pending = None, []
            self.history.clear()

    def _work(self):
        while True:
            with self.lock:
                if self.running is None and self.pending and not self.paused:
                    nxt = min(self.pending, key=lambda x: x[0])  # the lowest number runs first
                    self.pending.remove(nxt)
                    self.running = (nxt[1], nxt[2])
                    self.extra_of[nxt[1]] = nxt[3]
                    self.interrupted.discard(nxt[1])  # like ComfyUI: an interrupt is for one run, not the job forever
            if self.running is None:
                time.sleep(0.05)
                continue
            with self.lock:
                if self.running is None:
                    continue
                (pid, graph), start = self.running, self.starts
            cid = self.client_of.get(pid)
            sid, ks = next(((k, n) for k, n in graph.items() if n.get("class_type", "").startswith("KSampler")), ("0", {"inputs": {}}))
            seed = ks["inputs"].get("seed", ks["inputs"].get("noise_seed")) or 0
            seed = seed if isinstance(seed, int) else 0  # wired from another node
            steps = int(ks["inputs"].get("steps") or 8) if isinstance(ks["inputs"].get("steps"), (int, float)) else 8
            t_start = int(time.time() * 1000)
            col = (int(seed) * 2654435761) % (1 << 24)
            rgb = ((col >> 16) & 255, (col >> 8) & 255, col & 255)
            im = Image.new("RGB", (224, 288), rgb)
            self._emit(cid, {"type": "execution_start", "data": {"prompt_id": pid}})
            self._emit(cid, {"type": "executing", "data": {"node": sid, "prompt_id": pid}})
            for i in range(steps):  # one preview per step, brighter as it goes
                t0 = time.time()
                while time.time() - t0 < self.run_seconds / steps and pid not in self.interrupted and self.starts == start:
                    time.sleep(0.02)
                if pid in self.interrupted or self.starts != start:
                    break
                k = (i + 1) / steps
                buf = io.BytesIO()
                Image.new("RGB", (112, 144), tuple(int(c * k) for c in rgb)).save(buf, "PNG")
                self.preview = buf.getvalue()
                self._emit(cid, {"type": "progress", "data": {"value": i + 1, "max": steps, "prompt_id": pid, "node": sid}})
                self._emit(cid, (1).to_bytes(4, "big") + (2).to_bytes(4, "big") + self.preview)
            if self.starts != start:
                continue
            if pid in self.interrupted:  # like ComfyUI: an interrupted task ends in the history with an error
                self._emit(cid, {"type": "execution_interrupted", "data": {"prompt_id": pid, "node_id": sid}})
                with self.lock:
                    self.history[pid] = {"prompt": [0, pid, graph, self.extra_of.get(pid, {}), []], "outputs": {},
                                         "status": {"status_str": "error", "completed": False, "messages": [
                                             ["execution_start", {"prompt_id": pid, "timestamp": t_start}],
                                             ["execution_interrupted", {"prompt_id": pid, "timestamp": int(time.time() * 1000)}]]}}
                    self.running = None
                continue
            if self.fails:  # the engine could not do it (a test says with what): the job ends in the history with that error
                with self.lock:
                    self.history[pid] = {"prompt": [0, pid, graph, self.extra_of.get(pid, {}), []], "outputs": {},
                                         "status": {"status_str": "error", "completed": False, "messages": [
                                             ["execution_start", {"prompt_id": pid, "timestamp": t_start}],
                                             ["execution_error", {"prompt_id": pid, "exception_message": self.fails, **getattr(self, "fails_with", {})}]]}}
                    self.running = None
                continue
            writes = {k: n for k, n in graph.items() if n.get("class_type") in ("TextGenerate", "TextGenerateV2")}
            if writes and not any(n.get("class_type") == "SaveImage" for n in graph.values()):  # the prompt helper: a text, no image
                said = {k: f"Rewritten: {(n.get('inputs') or {}).get('prompt', '')}" for k, n in writes.items()}
                outputs = {k: {"text": [said[str(n['inputs']['source'][0])]]} for k, n in graph.items()
                           if n.get("class_type") == "PreviewAny" and str((n.get("inputs") or {}).get("source", [""])[0]) in said}
                sys_in = next(((n.get("inputs") or {}).get("system_prompt") for n in writes.values()), "")
                self.last_system = str((graph.get(str(sys_in[0])) or {}).get("inputs", {}).get("value", "") if isinstance(sys_in, list) else sys_in or "")
                with self.lock:
                    self.history[pid] = {"prompt": [0, pid, graph, self.extra_of.get(pid, {}), []], "outputs": outputs, "status": {"status_str": "success", "completed": True, "messages": [
                        ["execution_start", {"prompt_id": pid, "timestamp": t_start}],
                        ["execution_success", {"prompt_id": pid, "timestamp": int(time.time() * 1000)}]]}}
                    self.running = None
                for k, out in outputs.items():
                    self._emit(cid, {"type": "executed", "data": {"node": k, "prompt_id": pid, "output": out}})
                self._emit(cid, {"type": "executing", "data": {"node": None, "prompt_id": pid}})
                self._emit(cid, {"type": "execution_success", "data": {"prompt_id": pid}})
                continue
            checks = {k: n for k, n in graph.items() if n.get("class_type") in ("ShelfAsk", "ShelfCount", "ShelfHADM")}
            if checks and not any(n.get("class_type") == "SaveImage" for n in graph.values()):  # Inspect: answers, no image
                outputs = {}
                for k, n in checks.items():
                    ins = n.get("inputs") or {}
                    gate = ins.get("only_with_people")
                    if gate and not self.inspect_answers["counts"].get("people"):
                        ans = {"checker": ins.get("checker"), "skipped": "No people in the image."}
                    else:
                        ans = {"checker": ins.get("checker"), **self.inspect_answers.get(ins.get("checker"), {})}
                    outputs[k] = {"inspection": [ans]}
                    self._emit(cid, {"type": "executed", "data": {"node": k, "prompt_id": pid, "output": outputs[k]}})
                with self.lock:
                    self.history[pid] = {"prompt": [0, pid, graph, self.extra_of.get(pid, {}), []], "outputs": outputs, "status": {"status_str": "success", "completed": True, "messages": [
                        ["execution_start", {"prompt_id": pid, "timestamp": t_start}],
                        ["execution_success", {"prompt_id": pid, "timestamp": int(time.time() * 1000)}]]}}
                    self.running = None
                self._emit(cid, {"type": "executing", "data": {"node": None, "prompt_id": pid}})
                self._emit(cid, {"type": "execution_success", "data": {"prompt_id": pid}})
                continue
            self.counter += 1
            info = PngInfo()
            info.add_text("prompt", json.dumps(graph))
            for key, v in (self.extra_of.get(pid, {}).get("extra_pnginfo") or {}).items():
                info.add_text(key, json.dumps(v))  # as SaveImage: the canvas it came from, and whatever else was sent along
            self.out.mkdir(parents=True, exist_ok=True)
            save = next((k for k, n in graph.items() if n.get("class_type") == "SaveImage"), None)
            prefix = str(graph[save]["inputs"].get("filename_prefix") or "") if save else ""
            base = prefix.rsplit("/", 1)[-1] if prefix.rsplit("/", 1)[-1].startswith("cs-") else "ComfyUI_fake"  # named by its prefix, as ComfyUI
            sub = prefix.rsplit("/", 1)[0] if "/" in prefix else ""  # in the folder its prefix names, as ComfyUI: a space's own
            name = f"{base}_{self.counter:05d}_.png"
            saved = {}  # what the history says each saving node saved, as ComfyUI's does
            if not self.saves_nothing:
                (self.out / sub).mkdir(parents=True, exist_ok=True)
                im.save(self.out / sub / name, pnginfo=info)
            for k, n in graph.items():  # Keep as artifact: as Save Image, where its prefix says (ComfyShelf's .artifacts/)
                if n.get("class_type") == "ShelfArtifact":
                    pre = str((n.get("inputs") or {}).get("filename_prefix") or "artifact")
                    where = pre.rsplit("/", 1)[0] if "/" in pre else ""  # the folder its prefix names (the space's .artifacts/)
                    to = self.out / where
                    to.mkdir(parents=True, exist_ok=True)
                    kept = f"{pre.rsplit('/', 1)[-1]}_{self.counter:05d}_.png"
                    im.point(lambda v: v // 2).save(to / kept)  # a darker picture: an earlier step
                    saved[k] = {"images": [{"filename": kept, "subfolder": where, "type": "output"}]}
                    self._emit(cid, {"type": "executed", "data": {"node": k, "prompt_id": pid, "output": saved[k]}})
            for k, n in graph.items():  # every other node that saves (a video's, a sound's): said saved, as ComfyUI says it
                if k != save and n.get("class_type") != "ShelfArtifact" and "filename_prefix" in (n.get("inputs") or {}) and not self.saves_nothing:
                    saved[k] = {"images": [{"filename": f"{base}_{self.counter:05d}_.mp4", "subfolder": sub, "type": "output"}]}
            if save and not self.saves_nothing:
                saved[save] = {"images": [{"filename": name, "subfolder": sub, "type": "output"}]}
                self._emit(cid, {"type": "executed", "data": {"node": save, "prompt_id": pid, "output": saved[save]}})
            with self.lock:
                self.history[pid] = {"prompt": [0, pid, graph, self.extra_of.get(pid, {}), []], "outputs": saved, "status": {"status_str": "success", "completed": True, "messages": [
                    ["execution_start", {"prompt_id": pid, "timestamp": t_start}],
                    ["execution_success", {"prompt_id": pid, "timestamp": int(time.time() * 1000)}]]}}
                self.running = None
            self._emit(cid, {"type": "executing", "data": {"node": None, "prompt_id": pid}})
            self._emit(cid, {"type": "execution_success", "data": {"prompt_id": pid}})

    def _emit(self, client_id, msg):
        ws = self.sockets.get(client_id)
        if ws is None:
            return
        try:
            ws.send(msg if isinstance(msg, bytes) else json.dumps(msg))
        except Exception:
            self.sockets.pop(client_id, None)

    def handler(self):
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code, obj):
                self._bytes(code, json.dumps(obj).encode())

            def _bytes(self, code, b):
                self.send_response(code)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                p = self.path.split("?")[0]
                from urllib.parse import parse_qs, unquote
                qs = {k: v[0] for k, v in parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "").items()}
                if p == "/object_info":
                    return self._bytes(200, fake.every_node())
                if p == "/templates/index.json":  # ComfyUI's workflow templates: one, with its workflow and thumbnail
                    return self._json(200, [{"moduleName": "default", "title": "Basics", "type": "image", "templates": [
                        {"name": "default", "title": "Image generation", "description": "Text to image", "mediaType": "image", "mediaSubtype": "webp"}]}])
                if p == "/templates/default.json":
                    return self._json(200, {"last_node_id": 1, "last_link_id": 0, "links": [], "groups": [], "version": 0.4, "nodes": [
                        {"id": 1, "type": "EmptyLatentImage", "pos": [0, 0], "size": [300, 100], "flags": {}, "order": 0, "mode": 0,
                         "inputs": [], "outputs": [{"name": "LATENT", "type": "LATENT", "links": []}], "properties": {}, "widgets_values": [512, 512, 1]}]})
                if p == "/api/workflow_templates":
                    return self._json(200, {"some-pack": ["example"]})
                if p == "/internal/logs":
                    return self._json(200, "2026-12-04 Starting server\n")
                if p == "/comfyshelf/state":  # ComfyShelf's part of the engine: what it holds (None: an engine without it)
                    return self._json(200, fake.state) if fake.state is not None else self._json(404, {})
                if p == "/system_stats":
                    return self._json(200, {"system": {"comfyui_version": "0.47.2", "os": "posix", "python_version": "3.12"}, "devices": fake.devices})
                if p == "/userdata":  # ComfyUI's user folder: names under a folder
                    pre = qs.get("dir", "").rstrip("/") + "/"
                    return self._json(200, [k[len(pre):] for k in fake.user if k.startswith(pre)])
                if p.startswith("/userdata/"):
                    k = unquote(p[len("/userdata/"):])
                    return self._json(200, fake.user[k]) if k in fake.user else self._json(404, {})
                if p == "/view":
                    if qs.get("type") == "input":
                        data = fake.uploads.get(qs.get("filename", ""))
                    else:
                        f = fake.out / qs.get("subfolder", "") / qs.get("filename", "")
                        data = f.read_bytes() if f.is_file() else None
                    if data is None:
                        return self._json(404, {})
                    self.send_response(200)
                    self.send_header("content-type", "image/png")
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if p.startswith("/object_info/"):
                    node = p.rsplit("/", 1)[1]
                    d = fake.node_def(node)
                    return self._json(200, {node: d} if d else {})
                if p == "/queue":
                    with fake.lock:
                        run = [[0, fake.running[0], fake.running[1], {}, []]] if fake.running else []
                        pend = [[n, pid, g, extra, []] for n, pid, g, extra in fake.pending]
                    return self._json(200, {"queue_running": run, "queue_pending": [] if fake.manager else pend})
                if fake.manager and p == "/queue_manager/version":
                    return self._json(200, {"version": "fake"})
                if fake.manager and p == "/queue_manager/toggle":
                    fake.paused = not fake.paused
                    return self._json(200, {"paused": fake.paused})
                if fake.manager and p == "/queue_manager/playback":
                    return self._json(200, {"paused": fake.paused})
                if fake.manager and p == "/queue_manager/queue":
                    from urllib.parse import parse_qs
                    qs = {k: v[0] for k, v in parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "").items()}
                    page, size = int(qs.get("page", 0)), int(qs.get("page_size", 100))
                    with fake.lock:
                        run = [[0, fake.running[0], fake.running[1], {}, []]] if fake.running else []
                        pend = [[n, pid, g, extra, []] for n, pid, g, extra in sorted(fake.pending, key=lambda x: (x[0], x[3]["db_id"]))]
                    last = max(0, (len(pend) - 1) // size)
                    page = min(page, last)
                    return self._json(200, {"running": run, "pending": pend[page * size:(page + 1) * size],
                                            "info": {"total": len(pend), "page": page, "page_size": size, "last_page": last}})
                if p == "/history":
                    with fake.lock:
                        return self._json(200, dict(list(fake.history.items())[-200:]))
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
                    self.send_header("content-type", "image/png")
                    self.send_header("x-bleh-animation-duration", "1000")
                    self.end_headers()
                    self.wfile.write(fake.preview)
                    return
                self._json(404, {"error": "not found"})

            def do_DELETE(self):  # as ComfyUI: a user file deleted
                from urllib.parse import unquote
                k = unquote(self.path.split("?")[0][len("/userdata/"):]) if self.path.startswith("/userdata/") else None
                if k is None or k not in fake.user:
                    return self._json(404, {})
                del fake.user[k]
                self.send_response(204)
                self.end_headers()

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("content-length") or 0))
                if self.path == "/upload/image":  # multipart: the file into the input folder
                    from email.parser import BytesParser
                    from email.policy import default
                    msg = BytesParser(policy=default).parsebytes(b"Content-Type: " + self.headers["content-type"].encode() + b"\r\n\r\n" + raw)
                    f = next(part for part in msg.iter_parts() if part.get_filename())
                    keep = next((p.get_content() for p in msg.iter_parts() if p.get_param("name", header="content-disposition") == "overwrite"), "true")
                    name, stem, n = f.get_filename(), f.get_filename().rsplit(".", 1), 1
                    while keep.strip() != "true" and name in fake.uploads:  # as ComfyUI: "a (1).png"
                        name, n = f"{stem[0]} ({n}).{stem[1]}" if len(stem) > 1 else f"{stem[0]} ({n})", n + 1
                    fake.uploads[name] = f.get_content()
                    return self._json(200, {"name": name, "subfolder": "", "type": "input"})
                if self.path.startswith("/userdata/") and "/move/" in self.path:  # as ComfyUI: /userdata/{file}/move/{dest}
                    from urllib.parse import unquote
                    src, dest = (unquote(x) for x in self.path.split("?")[0][len("/userdata/"):].split("/move/"))
                    if src not in fake.user:
                        return self._json(404, {})
                    if dest in fake.user and "overwrite=true" not in self.path:
                        return self._json(409, {})
                    fake.user[dest] = fake.user.pop(src)
                    return self._json(200, {})
                if self.path.startswith("/userdata/"):
                    from urllib.parse import unquote
                    fake.user[unquote(self.path.split("?")[0][len("/userdata/"):])] = json.loads(raw)
                    return self._json(200, {})
                body = json.loads(raw or b"{}")
                if self.path == "/free":
                    fake.freed = True
                    return self._json(200, {})
                if self.path == "/interrupt":
                    with fake.lock:
                        if fake.running and fake.running[0] == body.get("prompt_id"):
                            fake.interrupted.add(fake.running[0])
                    return self._json(200, {})
                if fake.manager and self.path == "/queue_manager/reorder":  # like the extension: reuse the number slots
                    with fake.lock:
                        rows = sorted(fake.pending, key=lambda x: (x[0], x[3]["db_id"]))
                        ids = body["ids"]
                        moving = [r for r in rows if r[3]["db_id"] in ids]
                        rest = [r for r in rows if r[3]["db_id"] not in ids]
                        if body.get("destination"):
                            at = 0 if body["destination"] == "start" else len(rest)
                        else:
                            k = next(i for i, r in enumerate(rest) if r[3]["db_id"] == body["target_id"])
                            at = k + (body["position"] == "after")
                        new = rest[:at] + moving + rest[at:]
                        numbers = list(range(len(rows)))
                        fake.pending[:] = [(n, r[1], r[2], r[3]) for n, r in zip(numbers, new)]
                    return self._json(200, {"ids": ids, "changed": True})
                if fake.manager and self.path == "/queue_manager/selection":
                    with fake.lock:
                        fake.pending[:] = [x for x in fake.pending if x[3]["db_id"] not in set(body["ids"])]
                    return self._json(200, {"affected": len(body["ids"])})
                if self.path == "/queue":
                    with fake.lock:
                        if body.get("clear"):
                            fake.pending.clear()
                        fake.pending[:] = [x for x in fake.pending if x[1] not in set(body.get("delete", []))]
                    return self._json(200, {})
                if self.path == "/history":  # like ComfyUI: entries deleted
                    with fake.lock:
                        for pid in body.get("delete", []):
                            fake.history.pop(pid, None)
                    return self._json(200, {})
                if self.path != "/prompt":
                    return self._json(404, {})
                if fake.reject:
                    return self._json(400, fake.reject)
                pid = body.get("prompt_id") or str(uuid.uuid4())  # like ComfyUI: your own id, or one it makes
                fake.received.append(body["prompt"])
                extra = dict(body.get("extra_data") or {})
                if body.get("client_id"):
                    extra["client_id"] = body["client_id"]
                fake.client_of[pid] = extra.get("client_id")
                fake.db_id += 1
                extra["db_id"] = fake.db_id
                with fake.lock:  # like ComfyUI: a number you give, else the next one ("front": negative, ahead of all)
                    if "number" in body:
                        number = float(body["number"])
                    else:
                        number = -fake.number if body.get("front") else fake.number
                        fake.number += 1
                    fake.pending.append((number, pid, body["prompt"], extra))
                self._json(200, {"prompt_id": pid, "number": number, "node_errors": {}})

        return H

    def every_node(self) -> bytes:
        """/object_info's answer, 2.5 MB. What no test changes is written once: each app a test starts asks for all of it."""
        changing = {*OPTIONS, *SAMPLING_LISTS, *self.installed, "UpscaleModelLoader", "LoadImage", "UltralyticsDetectorProvider"}
        said = []
        for k in dict.fromkeys([*REAL, *DEFS, *OPTIONS, "FaceDetailer", *self.installed]):
            if k in changing:
                text = json.dumps(self.node_def(k))
            else:
                text = _WRITTEN.get(k) or _WRITTEN.setdefault(k, json.dumps(self.node_def(k)))
            if text != "null":
                said.append(f"{json.dumps(k)}: {text}")
        return ("{" + ", ".join(said) + "}").encode()

    def node_def(self, node: str) -> dict | None:
        """A node's definition, None when this ComfyUI lacks it (the Impact Pack switched off)."""
        if node in self.installed:
            return self.installed[node]
        if node in ("ShelfAsk", "ShelfCount", "ShelfHADM"):
            return {"name": node, "input": {"required": {"image": ["IMAGE"], "checker": ["STRING", {}]}}, "output": ["SHELF_INSPECTION"]} if self.inspect_nodes else None
        if node in ("FaceDetailer", "UltralyticsDetectorProvider") and not self.impact:
            return None
        if node == "FaceDetailer":
            d = {"name": node, "input": {"required": json.loads(json.dumps(FACE_DETAILER))}, "output": ["IMAGE", "IMAGE", "IMAGE", "MASK", "DETAILER_PIPE", "IMAGE"]}
        lists = OPTIONS | {"UpscaleModelLoader": {"model_name": self.upscalers}, "LoadImage": {"image": sorted({"face_ref.png", *self.uploads})},
                           "UltralyticsDetectorProvider": {"model_name": ["bbox/face_yolov8m.pt", "segm/person_yolov8m-seg.pt"]}}
        if node in REAL or node in DEFS:
            d = json.loads(json.dumps(REAL.get(node) or DEFS[node]))
            for part, specs in (DEFS.get(node, {}).get("input") or {}).items():  # the engine's files (none on CI): any, as derived
                for k, spec in specs.items():
                    real = (d["input"].get(part) or {}).get(k)
                    if k not in lists.get(node, {}) and real and spec and spec[0] == "STRING" and (real[0] == [] or real[0] == "COMBO" and not real[1].get("options")):
                        d["input"][part][k] = spec
        elif node in lists:  # a custom loader a test installs (GGUF)
            d = {"name": node, "input": {"required": {}}, "output": ["CLIP"] if "CLIP" in node else ["MODEL"]}
        elif node != "FaceDetailer":
            return None
        req = d.setdefault("input", {}).setdefault("required", {})

        def put(k: str, v: list) -> None:  # a list in place of the engine's, the input's options kept (image_upload...)
            old = req.get(k) or []
            opts = {a: b for a, b in (old[1] if len(old) > 1 and isinstance(old[1], dict) else {}).items() if a != "options"}
            req[k] = [v, opts]
        for k, v in lists.get(node, {}).items():
            put(k, v)
        for k in SAMPLING_LISTS.get(node, ()):
            put(k, OPTIONS["KSampler"]["sampler_name" if k == "sampler_name" else "scheduler"])
        return d

    def serve(self, port: int = 0) -> ThreadingHTTPServer:
        srv = ThreadingHTTPServer(("127.0.0.1", port), self.handler())
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv

    def serve_ws(self, port: int = 0):
        """ComfyUI's /ws?clientId=..., on its own port (the HTTP server above can't upgrade)."""
        from urllib.parse import parse_qs, urlparse

        from websockets.sync.server import serve

        def handle(ws):
            cid = parse_qs(urlparse(ws.request.path).query).get("clientId", [""])[0]
            self.sockets[cid] = ws  # like ComfyUI: a reconnect with the same id replaces the old one
            ws.send(json.dumps({"type": "status", "data": {"status": {"exec_info": {"queue_remaining": len(self.pending)}}, "sid": cid}}))
            for _ in ws:  # until it closes
                pass

        srv = serve(handle, "127.0.0.1", port)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv


if __name__ == "__main__":
    import sys
    fc = FakeComfy(Path(sys.argv[1]), run_seconds=float(sys.argv[3]) if len(sys.argv) > 3 else 2.0)
    s = fc.serve(int(sys.argv[2]) if len(sys.argv) > 2 else 8188)
    w = fc.serve_ws(int(sys.argv[4]) if len(sys.argv) > 4 else 0)
    print("fake ComfyUI on", s.server_address, "websocket on", w.socket.getsockname())
    while True:
        time.sleep(3600)
