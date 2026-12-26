"""The server for the browser tests (web/e2e): a demo library (tests/samples.py), scanned, with a stand-in
ComfyUI (tests/fake_comfy.py) holding the queue, all in a fresh temporary folder.

  python -m tests.e2e_server [API_PORT]    (web/playwright.config.ts starts it)
"""
import os
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="shelf-e2e-"))
os.environ.update(SCAN_DIRS=str(TMP / "images"), APP_DATA_DIR=str(TMP / "data"), COMFYSHELF_STRICT_API="1", ENGINE_CONFIG=str(TMP / "engine"))
SHA = "c" * 40


ASKED: list = []  # what the stand-in builder was asked to do to one card's engine, or to the choice of cards
CARDS = [{"n": 1, "used": True, "device": "card0"}, {"n": 2, "used": True, "device": "card1"}]  # the machine's cards, as that builder lists them



def _loras() -> dict[str, list[str]]:
    from tests import fake_comfy
    return {n: list(fake_comfy.OPTIONS[n]["lora_name"]) for n in ("LoraLoader", "LoraLoaderModelOnly")}


LORAS_AT_START = _loras()

def manager_world(on_built=lambda packs: None) -> None:
    """The engine's config as ./shelf makes it (built as set), ComfyUI-Manager's lists (a few made-up
    entries, as if fetched today), and a builder that "builds" in a second."""
    import json
    import shutil
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    cfg = TMP / "engine"
    (cfg / "built").mkdir(parents=True)
    for d in (cfg, cfg / "built"):
        (d / "comfyui.txt").write_text("v0.47.2\n")
        (d / "packs.txt").write_text(f"# FaceDetailer\nhttps://github.com/ltdrdata/ComfyUI-Impact-Pack {SHA}\n")
    cache = TMP / "data" / "manager"
    cache.mkdir(parents=True)
    (cache / "custom-node-list.json").write_text(json.dumps({"custom_nodes": [
        {"title": "ComfyMath", "author": "evanspearman", "reference": "https://github.com/evanspearman/ComfyMath",
         "files": ["https://github.com/evanspearman/ComfyMath"], "install_type": "git-clone", "description": "Math nodes"},
        {"title": "Some Nodes", "author": "someone", "reference": "https://github.com/someone/Some-Nodes",
         "files": ["https://github.com/someone/Some-Nodes"], "install_type": "git-clone", "description": "Things"},
        {"title": "ComfyUI Impact Pack", "author": "Dr.Lt.Data", "reference": "https://github.com/ltdrdata/ComfyUI-Impact-Pack",
         "files": ["https://github.com/ltdrdata/ComfyUI-Impact-Pack"], "install_type": "git-clone", "description": "Detailers"}]}))
    (cache / "github-stats.json").write_text(json.dumps({"https://github.com/someone/Some-Nodes": {"stars": 50}}))
    (cache / "extension-node-map.json").write_text(json.dumps({"https://github.com/evanspearman/ComfyMath": [["CM_IntToFloat"], {"title_aux": "ComfyMath"}],
                                                              "https://github.com/someone/Some-Nodes": [["SN_Thing"], {"title_aux": "Some Nodes"}]}))
    from app import manager
    manager.head_commit = lambda url, timeout=20: SHA  # no network: every repository is at SHA
    from app import sources
    for s in sources.ALL:  # and models are found in ComfyUI-Manager's list (the one above) only
        if s.id != "comfyui-manager":
            s.search = lambda q, limit: []
    (cache / "model-list.json").write_text(json.dumps({"models": [
        {"name": "4x UltraSharp", "type": "upscale", "base": "upscale", "save_path": "default", "filename": "4x-UltraSharp.pth",
         "url": "https://example.com/4x.pth", "size": "67MB", "description": "An upscaler"}]}))
    remote = {"on": False}
    ts = {"state": "off"}  # the page's Tailscale node: asks to be signed in, then runs
    state = {"running": False, "ok": None, "started": None, "finished": None, "step": None, "task": None, "log": []}

    asked, cards = ASKED, CARDS

    signed_in_at = [0.0]

    class Builder(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path == "/remote":
                remote["on"] = json.loads(self.rfile.read(int(self.headers["content-length"])))["on"]
                state.update(running=False, ok=True, started=time.time(), step=None, task="remote", log=[])
                self.send_response(202)
                self.end_headers()
                self.wfile.write(b"{}")
                return
            if self.path == "/tailscale":
                on = json.loads(self.rfile.read(int(self.headers["content-length"])))["on"]
                ts.clear()
                ts.update({"state": "login", "login": "https://login.tailscale.com/a/e2e"} if on else {"state": "off"})
                signed_in_at[0] = time.time() + 3  # someone signs in, in another tab, a few seconds later
                state.update(running=False, ok=True, started=time.time(), step=None, task="tailscale", log=[])
                self.send_response(202)
                self.end_headers()
                self.wfile.write(b"{}")
                return
            if self.path.startswith("/engine/") or self.path == "/cards":  # one card's engine, or which cards are used: done at once
                n = int(self.headers.get("content-length") or 0)
                asked.append((self.path, json.loads(self.rfile.read(n) or b"{}")))
                if self.path == "/cards":
                    want = asked[-1][1].get("cards")
                    for card in cards:
                        card["used"] = want == "all" or card["n"] in want
                state.update(running=False, ok=True, started=time.time(), step=None, task="engine", log=[])
                self.send_response(202)
                self.end_headers()
                self.wfile.write(b"{}")
                return
            if self.path == "/import":  # brings in a pack, as ./shelf import does
                state.update(running=True, ok=None, started=time.time(), step="importing", task="import", log=["Importing ComfyUI from /srv/ComfyUI"])

                def imported():
                    with open(cfg / "packs.txt", "a") as f:
                        f.write(f"# from your ComfyUI (Some-Pack)\nhttps://github.com/someone/Some-Pack {SHA}\n")
                    state.update(running=False, ok=True, step=None, log=[*state["log"], "  node packs: 1 added"])
                threading.Timer(1.0, imported).start()
                self.send_response(202)
                self.end_headers()
                self.wfile.write(b"{}")
                return
            state.update(running=True, ok=None, started=time.time(), step="building", task="build", log=["#1 building the engine"])

            def done():
                for f in ("comfyui.txt", "packs.txt"):
                    shutil.copyfile(cfg / f, cfg / "built" / f)
                on_built((cfg / "packs.txt").read_text())
                state.update(running=False, ok=True, step=None, log=[*state["log"], "#2 done"])
            threading.Timer(1.0, done).start()
            self.send_response(202)
            self.end_headers()
            self.wfile.write(b"{}")

        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            if self.path.startswith("/remote"):
                self.wfile.write(json.dumps({"on": remote["on"], "address": "http://shelfbox:8865" if remote["on"] else None}).encode())
                return
            if self.path.startswith("/tailscale"):
                self.wfile.write(json.dumps(ts).encode())
                if ts["state"] == "login" and time.time() >= signed_in_at[0]:  # signed in, a few seconds after the link was shown
                    ts.clear()
                    ts.update(state="running", address="https://comfyshelf.tail-e2e.ts.net")
                return
            if self.path.startswith("/cards"):
                self.wfile.write(json.dumps({"cards": cards}).encode())
                return
            if self.path.startswith("/import/find"):
                self.wfile.write(json.dumps({"folders": ["/srv/ComfyUI", "/home/me/ComfyUI"]}).encode())
                return
            if self.path.startswith("/import"):
                found = "folder=%2Fsrv%2FComfyUI" in self.path
                self.wfile.write(json.dumps({"comfyui": "yes", "models": "copy", "models_size": "212G", "models_files": "340", "images": "link",
                                             "images_size": "3.1G", "images_files": "2210", "free": "90G", "workflows": "12", "packs": "1"}
                                            if found else {"comfyui": "no"}).encode())
                return
            self.wfile.write(json.dumps(state).encode())

        def log_message(self, *a):
            pass
    b = ThreadingHTTPServer(("127.0.0.1", 0), Builder)
    threading.Thread(target=b.serve_forever, daemon=True).start()
    os.environ["BUILDER_URL"] = f"http://127.0.0.1:{b.server_address[1]}"


def explorer_world() -> None:
    """The model sites as two made-up catalogues (no network): Civitai with two models, Hugging Face with one.
    Their pictures are the demo library's thumbnails, and a download "arrives" in a second."""
    from app import explore, manager
    from app.explore import civitai, huggingface

    def pic(n: int, level: int = 1, meta: bool = True) -> dict:
        return {"url": f"/thumb/@{n}", "type": "image", "nsfwLevel": level, "width": 832, "height": 1216,
                **({"meta": {"prompt": "a quiet cafe, morning light", "negativePrompt": "blurry", "sampler": "Euler a", "steps": 28, "cfgScale": 5, "seed": 7}} if meta else {})}

    cafe = {"id": 11, "name": "Cafe Style", "type": "LORA", "nsfw": False, "creator": {"username": "ana"}, "stats": {"downloadCount": 15300, "thumbsUpCount": 420},
            "description": "<p>A warm cafe look.</p><p>Strength 0.6 to 0.9 works best.</p>", "tags": ["style", "interior"],
            "modelVersions": [
                {"id": 111, "name": "v2", "baseModel": "SDXL 1.0", "trainedWords": ["cafestyle", "warm light"], "publishedAt": "2026-11-01T00:00:00Z",
                 "files": [{"name": "cafe_style_v2.safetensors", "sizeKB": 223000, "type": "Model", "primary": True, "downloadUrl": "https://civitai.com/api/download/models/111",
                            "hashes": {"SHA256": "ABCD"}, "metadata": {"format": "SafeTensor"}}],
                 "images": [pic(1), pic(2, meta=False), pic(3)]},
                {"id": 110, "name": "v1", "baseModel": "SD 1.5", "trainedWords": ["cafe"], "publishedAt": "2026-06-01T00:00:00Z",
                 "files": [{"name": "cafe_style_v1.safetensors", "sizeKB": 148000, "type": "Model", "primary": True, "downloadUrl": "https://civitai.com/api/download/models/110",
                            "hashes": {"SHA256": "ABCE"}, "metadata": {"format": "SafeTensor"}}],
                 "images": [pic(4)]}]}
    real = {"id": 12, "name": "Street Realism XL", "type": "Checkpoint", "nsfw": False, "creator": {"username": "bo"}, "stats": {"downloadCount": 2100000, "thumbsUpCount": 88000},
            "description": "<p>A photographic checkpoint.</p>", "tags": ["photo"],
            "modelVersions": [{"id": 121, "name": "v4", "baseModel": "SDXL 1.0", "trainedWords": [], "publishedAt": "2026-10-01T00:00:00Z",
                               "files": [{"name": "street_realism_v4.safetensors", "sizeKB": 6800000, "type": "Model", "primary": True,
                                          "downloadUrl": "https://civitai.com/api/download/models/121", "hashes": {"SHA256": "ABCF"}, "metadata": {"format": "SafeTensor"}}],
                               "images": [pic(5), pic(6)]}]}
    models = {"11": cafe, "12": real}

    def real_pictures(answer: dict) -> dict:
        """The n-th picture of the demo library, by the id the scan gave it."""
        import json
        import re

        from app import db
        ids = [r[0] for r in db.connect().execute("SELECT id FROM images ORDER BY id LIMIT 12")]
        return json.loads(re.sub(r"/thumb/@(\d+)", lambda m: f"/thumb/{ids[int(m.group(1)) % len(ids)]}", json.dumps(answer)))

    def fake_civitai(url: str) -> dict:
        if "imageId=" in url:  # one picture, with what the site keeps beside it (a list of a model's pictures leaves it out)
            assert "withMeta=true" in url
            pid = int(url.split("imageId=")[1].split("&")[0])
            return {"items": [{"id": pid, "url": f"/thumb/{pid}", "type": "image", "nsfwLevel": 1, "width": 896, "height": 1152,
                               "meta": {"prompt": "a girl reading by a window", "negativePrompt": "lowres, bad hands", "steps": 8, "cfgScale": 1.5, "sampler": "LCM", "seed": 124428233,
                                        "Size": "896x1152", "Model": "CyberRealisticXL_V2", "Schedule type": "Exponential", "Hires upscale": 1.5, "Hires steps": 8,
                                        "Denoising strength": 0.15, "Hires upscaler": "4x_NickelbackFS"}}]}
        if "/api/v1/images" in url:
            return real_pictures({"items": [pic(7), pic(8)]})
        if "/enums" in url:
            return {"ActiveBaseModel": ["SD 1.5", "SDXL 1.0", "Flux.1 D"]}
        if "/model-versions/by-hash/" in url:  # every file here is Cafe Style's older version
            return real_pictures({**cafe["modelVersions"][1], "modelId": 11, "model": {"name": "Cafe Style", "type": "LORA", "nsfw": False}})
        if "/api/v1/models/" in url:
            return real_pictures(models.get(url.rsplit("/", 1)[-1].split("?")[0], {}))
        if "query=many" in url:  # pages of two, four of them: a screen takes more than one
            n = int(url.split("cs_page=")[1]) if "cs_page=" in url else 1
            items = [{**cafe, "id": 100 + 2 * n + k, "name": f"Many {2 * n + k - 1}"} for k in (0, 1)]
            return real_pictures({"items": items, "metadata": {"nextPage": f"https://civitai.com/api/v1/models?query=many&cs_page={n + 1}" if n < 4 else None}})
        found = [m for m in models.values() if "query=street" not in url or m is real]
        return real_pictures({"items": found, "metadata": {}})

    def fake_hf(url: str):
        repo = {"id": "black/flux-dev", "tags": ["text-to-image"], "downloads": 5200000, "likes": 9000, "pipeline_tag": "text-to-image", "gated": "auto",
                "lastModified": "2026-10-01", "cardData": {"license": "other"}, "siblings": [{"rfilename": "flux1-dev.safetensors", "size": 23800000000}]}
        return (repo, None) if "/api/models/black" in url else ([repo], None)

    from tests import fake_comfy

    def arrive(d: manager.Download, dest: Path, token: str | None) -> None:
        if d.url.endswith("/121") and token != "right-key":  # this one's creator asks downloaders to sign in
            d.state, d.error = "failed", manager._refused(d, 401, "Unauthorized", bool(token))
            return
        d.state, d.total = "downloading", 100
        steps = range(5, 101, 5) if d.url.endswith("/slow.safetensors") else (30, 60, 100)  # this one comes slowly: time to pause it
        for done in steps:
            time.sleep(0.4)
            if d.state == "cancelled":
                return
            if d.state == "paused":  # stopped where it was, as a real download is
                from app import events
                events.emit("download.paused", None, id=d.id, done=d.done, total=d.total)
                return
            d.done = done
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"x")
        d.state = "done"
        explore._base._have = (0.0, {})
        if d.folder == "loras":  # the engine lists it now, as ComfyUI does a file put in its folder
            for node in ("LoraLoader", "LoraLoaderModelOnly"):
                if d.filename not in fake_comfy.OPTIONS[node]["lora_name"]:
                    fake_comfy.OPTIONS[node]["lora_name"].append(d.filename)
        manager._engines_look_again()  # as a real download ends: the lists read again, then the news
        from app import events
        events.emit("download.ended", None, name=d.filename, state=d.state, error=d.error, user=d.user)

    civitai._get, huggingface._get, manager._download = fake_civitai, fake_hf, arrive
    from app.inspection import jobs as inspect_jobs  # a stand-in download is a byte, not the model's size: there is enough
    inspect_jobs.installed = lambda m: all(inspect_jobs._dest(m, f.name).is_file() for f in m.files)
    huggingface._raw = lambda url: ""  # a model's README (its pictures): none here, and the real site is never asked
    (TMP / "models" / "loras").mkdir(parents=True)
    (TMP / "models" / "loras" / "cafe_style_v1.safetensors").write_bytes(b"x")  # one file is here already
    manager._models_root = lambda: TMP / "models"


def offline() -> None:
    """Only this machine is reached: an address elsewhere fails at once, as with no network, and is named in the
    server's log. A test that reached the real sites would depend on them (and on this machine being online)."""
    import urllib.error
    import urllib.parse
    import urllib.request
    real = urllib.request.urlopen

    def here_only(url, *a, **k):
        host = urllib.parse.urlsplit(url.full_url if isinstance(url, urllib.request.Request) else url).hostname
        if host not in ("127.0.0.1", "localhost", "::1"):
            print(f"e2e: not reached, outside this machine: {host}", file=sys.stderr)
            raise urllib.error.URLError(f"{host} is not reached in the browser tests")
        return real(url, *a, **k)
    urllib.request.urlopen = here_only


def editor_world() -> None:
    """The video editor (extensions/editor) beside the API, as ./shelf runs it, when this machine can render with it (melt and
    ffmpeg installed): its folder is the demo library's. The Editor tab's tests skip themselves without it."""
    import shutil
    import socket
    import threading
    if not (shutil.which("melt") and shutil.which("ffmpeg")):
        return
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions/editor/service"))
    import uvicorn
    from reel.main import app_from_env
    app = app_from_env({"REEL_DATA": str(TMP / "editor"), "REEL_FOLDERS": f"output={TMP / 'images'}", "REEL_DELIVER": "output"})
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    threading.Thread(target=uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")).run, daemon=True).start()
    os.environ["EDITOR_URL"] = f"http://127.0.0.1:{port}"


def main(port: int) -> None:
    import uvicorn

    offline()
    editor_world()

    from tests.fake_comfy import FakeComfy
    from tests.samples import make_demo
    if os.environ.get("E2E_LIBRARY") == "drawn":  # a library to look at, for the screenshots of the documentation (tools/screenshots)
        from tools.demo_library import make as make_demo
    make_demo(TMP / "images")
    old = time.time() - 3600
    for p in [] if os.environ.get("E2E_LIBRARY") else (TMP / "images").rglob("*.png"):
        os.utime(p, (old, old))
    fc = FakeComfy(TMP / "images" / ".staging", run_seconds=0.5)  # as the engine: new images land in the staging folder
    fc.paused = True  # jobs stay in the queue: the tests look at them there
    from app import access
    access.leave_open()  # the first visit's question answered (security.spec.ts asks it again)
    thing = {"name": "SN_Thing", "display_name": "Thing", "category": "things", "input": {"required": {"a": ["INT", {"default": 0}]}},
             "output": ["FLOAT"], "output_name": ["FLOAT"], "output_node": False}
    manager_world(lambda packs: fc.installed.update(SN_Thing=thing) if "Some-Nodes" in packs else None)  # built with the pack: its node
    explorer_world()
    srv = fc.serve()
    # for a test that watches a job run: the stand-in's queue let go, or held again (POST /api/test/engine?paused=false&seconds=3)
    import app.web as web_app

    def engine(paused: bool, seconds: float = 0.5):
        fc.paused, fc.run_seconds = paused, seconds  # seconds: how long a job takes (long enough to be watched)
        return {"paused": fc.paused}
    web_app.app.add_api_route("/api/test/engine", engine, methods=["POST"])
    web_app.app.router.routes.insert(0, web_app.app.router.routes.pop())

    # for a test of a machine with two cards: a second stand-in engine beside the first (POST /api/test/engines?n=2), or the one again (n=1)
    from app import comfy as comfy_, engines as engines_
    one = engines_.machine
    second: dict = {}

    def engines(n: int = 1, seconds: float = 20):
        from app import db as db_
        engines_.set_stopped(db_.connect(), None, False)  # every card the queue's again
        for card in CARDS:
            card["used"] = True
        if n < 2:
            engines_.machine = one
            return {"engines": 1}
        if not second:
            other = FakeComfy(TMP / "images" / ".staging", run_seconds=seconds)
            second.update(fake=other, srv=other.serve())
        second["fake"].run_seconds = seconds
        with second["fake"].lock:
            second["fake"].pending.clear()
        first = engines_.Engine("gpu0", one.first.client, "Card A", one.first.monitor)
        engines_.machine = engines_.Engines([first, engines_.Engine("gpu1", comfy_.Client(f"http://127.0.0.1:{second['srv'].server_address[1]}"), "Card B")])
        return {"engines": 2}
    web_app.app.add_api_route("/api/test/engines", engines, methods=["POST"])
    web_app.app.router.routes.insert(0, web_app.app.router.routes.pop())

    # for the model archive's tests: an archive folder on a stand-in drive, with a models folder beside it
    # (POST /api/test/archive?mode=on, unreachable: its drive gone, off: no archive)
    def archive_world(mode: str = "on", big_gb: int = 0):
        import os
        import shutil
        from app import archive, folders, prefs
        drive, models = TMP / "archive-drive", TMP / "archive-models"
        if mode == "off":
            for k in ("MODELS2_ID", "MODELS2_DIR", "MODELS2_SUB", "MODELS2_ROLE"):
                os.environ.pop(k, None)
            prefs.put("models.folder2.folder", None)
            prefs.put("models.folder2.role", None)
            shutil.rmtree(drive, ignore_errors=True)
            shutil.rmtree(models, ignore_errors=True)
            return {"mode": mode}
        os.environ.update(MODELS2_ID="e2e0e2e0e2e0e2e0", MODELS2_DIR="/mnt/archive/models", MODELS2_SUB="models", MODELS2_ROLE="archive")
        folders.MOUNTS = {2: drive, 3: TMP / "folder3-drive"}
        folders.builtin_dir = lambda: models
        prefs.put("models.folder2.folder", "/mnt/archive/models")
        prefs.put("models.folder2.role", "archive")
        marker = drive / "models" / folders.MARKER
        if mode == "unreachable":
            marker.unlink(missing_ok=True)
        else:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text("e2e0e2e0e2e0e2e0\n")
            mine = models / "checkpoints" / "juggernautXL_ragnarok.safetensors"
            mine.parent.mkdir(parents=True, exist_ok=True)
            def whole(p, size: int) -> None:  # a whole .safetensors file of this size (sparse: its tensor is zeros)
                import json
                import struct
                n = size - 8 - 128  # the header: 128 bytes, its JSON padded with spaces
                head = json.dumps({"t": {"dtype": "U8", "shape": [n], "data_offsets": [0, n]}}).encode().ljust(128)
                with open(p, "wb") as f:
                    f.write(struct.pack("<Q", len(head)) + head)
                    f.truncate(size)
            if not mine.exists() and not (drive / "models" / "checkpoints" / mine.name).exists():
                whole(mine, 4096)
            if big_gb:  # a big model (a sparse file): what Always keep and the size limit weigh
                whole(models / "checkpoints" / "sdxl_base.safetensors", big_gb * 1_000_000_000)
            archive._reconciled = 0.0
        archive.work()
        return {"mode": mode}
    web_app.app.add_api_route("/api/test/archive", archive_world, methods=["POST"])
    web_app.app.router.routes.insert(0, web_app.app.router.routes.pop())
    from app import jobs, prefs
    from app.context import settings
    for k, v in (("comfy.server.url", f"http://127.0.0.1:{srv.server_address[1]}"), ("library.scan.every_minutes", 0),
                 ("library.scan.min_age", 0), ("gallery.scores.on", False)):
        prefs.put(k, v)
    from app import context
    ws = fc.serve_ws()  # the engine's live side: the node at work, its steps, its previews
    context.monitor.ws_url = f"ws://127.0.0.1:{ws.socket.getsockname()[1]}/ws?clientId={context.monitor.client_id}"
    context.monitor._moved.set()
    jobs.run_now("scan", settings)
    from app import db
    demo = {r[0] for r in db.connect().execute("SELECT id FROM images")}

    def unmake():
        """The images made since the start, gone (a test that ran jobs leaves the library as the others expect it)."""
        jobs.run_now("watch", settings)
        c = db.connect()
        made = [r for r in c.execute("SELECT id, path FROM images") if r["id"] not in demo]
        for r in made:
            Path(r["path"]).unlink(missing_ok=True)
        c.executemany("DELETE FROM images WHERE id = ?", [(r["id"],) for r in made])
        c.execute("UPDATE queue SET finished_at = 0 WHERE state = 'done'")  # their images are not on their way any more
        c.commit()
        return {"gone": len(made)}
    web_app.app.add_api_route("/api/test/unmake", unmake, methods=["POST"])

    def drop_video(name: str = "cs-9~feedbeef_00001_.mp4", steps: int = 2, seed: int = 5):
        """A video the engine writes into the staging folder, as it does: in parts, over a second or two, the
        workflow's prompt in its metadata at the end. Another seed: another video (the same twice is kept once)."""
        import threading

        from app import users
        from tests.samples import write_mp4
        g = {"3": {"class_type": "KSampler", "inputs": {"seed": seed, "steps": 4, "cfg": 1, "sampler_name": "euler", "scheduler": "simple",
                                                        "denoise": 1, "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}},
             "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "juggernautXL_ragnarok.safetensors"}},
             "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 64, "height": 48, "batch_size": 1}},
             "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "a video arrives", "clip": ["4", 1]}},
             "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["4", 1]}},
             "9": {"class_type": "SaveVideo", "inputs": {"filename_prefix": "x", "video": ["3", 0]}}}
        full = write_mp4(TMP / "video-src" / name, g, frames=40).read_bytes()
        dest = TMP / "images" / ".staging" / users.own_slug(users.ROOT) / name  # the space's own folder, as a job's files
        dest.parent.mkdir(parents=True, exist_ok=True)

        def write():
            for k in range(1, steps + 1):
                dest.write_bytes(full[: len(full) * k // steps])
                time.sleep(1.2)
        threading.Thread(target=write, daemon=True).start()
        return {"ok": True}
    web_app.app.add_api_route("/api/test/drop-video", drop_video, methods=["POST"])
    web_app.app.router.routes.insert(0, web_app.app.router.routes.pop())
    web_app.app.router.routes.insert(0, web_app.app.router.routes.pop())
    db.set_setting(db.connect(), "import_offered", "1")  # answered (start.spec.ts offers it again)
    db.connect().commit()
    # What people (and so tests) write, as it is at the start, put back by each reset: a setting, a note, an alias, a
    # prompt's name, a correction of the prompt helper, a user. What the server works out on its own from the files
    # (likeness, scores, which model was used last, how long jobs take) is left as it is: put back, it would be worked
    # out again before every test. The images, the queue and its submissions are put back their own way below.
    kept = {t: [tuple(r) for r in db.connect().execute(f"SELECT * FROM {t}")] for t in (
        "settings", "attribute_values", "attribute_defs", "attribute_show", "attribute_modules", "attribute_off", "inspections", "inspect_jobs",
        "aliases", "notes", "prompts", "prompt_rewrites", "moves", "run_counts", "profiles", "users", "user_profiles", "signed_out")}
    models_at_start = {p for p in (TMP / "models").rglob("*") if p.is_file()}

    def reset():
        """The server as each test expects to find it, whatever the test before left behind (a failed test tidies
        nothing): the stand-in engine holding an empty queue, no jobs, the settings, labels and attributes of the start, the
        models folder as it was, nothing in the trash, and no image made since."""
        from app import explore, jobqueue, manager, queue as queue_view
        with fc.lock:
            fc.pending.clear()
            fc.reject, fc.impact = None, True
        fc.paused, fc.run_seconds = True, 0.5
        engines(1)  # one engine again
        if second:
            with second["fake"].lock:
                second["fake"].pending.clear()
            if second["fake"].running:
                second["fake"].interrupted.add(second["fake"].running[0])
        for _ in range(100):  # a job at work ends first (its image is unmade below)
            if fc.running is None:
                break
            fc.interrupted.add(fc.running[0])
            time.sleep(0.05)
        c = db.connect()
        with jobqueue._lock:
            c.execute("DELETE FROM job_info")  # with the queue, as the app removes them: a job's words left behind would be found by a search
            c.execute("DELETE FROM queue")
            c.execute("DELETE FROM submissions")
            for t, rows in kept.items():
                c.execute(f"DELETE FROM {t}")
                if rows:
                    c.executemany(f"INSERT INTO {t} VALUES ({','.join('?' * len(rows[0]))})", rows)
            c.commit()
        queue_view._info.clear()
        queue_view._sums.clear()  # the sums of a queue that is gone (its rows' numbers are used again)
        prefs.forget()
        for f in [p for p in (TMP / "models").rglob("*") if p.is_file() and p not in models_at_start]:
            f.unlink()  # a model a test downloaded: not there for the next one
        manager.downloads.clear()
        from tests import fake_comfy
        for node in ("LoraLoader", "LoraLoaderModelOnly"):  # the engine's LoRAs as at the start (a download adds one)
            fake_comfy.OPTIONS[node]["lora_name"][:] = LORAS_AT_START[node]
        from app import importing
        importing.stop()  # an import a test left: stopped, then nothing of it kept
        for _ in range(100):
            try:
                importing.forget()
                break
            except importing.Busy:
                time.sleep(0.05)
        explore._base._have = (0.0, {})
        from app import attributes, counts
        attributes.reload()  # the attributes and modules of the start, whatever a failed test left defined
        counts.setup(c)
        from app import trash
        for (profile,) in c.execute("SELECT DISTINCT profile FROM images WHERE trashed IS NOT NULL").fetchall():
            trash.restore(c, settings, profile, None)  # an image a test left in the trash: back in the gallery
        return unmake()
    web_app.app.add_api_route("/api/test/reset", reset, methods=["POST"])
    web_app.app.router.routes.insert(0, web_app.app.router.routes.pop())
    uvicorn.run("app.web:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8774)
