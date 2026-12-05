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
    state = {"running": False, "ok": None, "started": None, "finished": None, "step": None, "task": None, "log": []}

    class Builder(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path == "/remote":
                remote["on"] = json.loads(self.rfile.read(int(self.headers["content-length"])))["on"]
                state.update(running=False, ok=True, step=None, task="remote", log=[])
                self.send_response(202)
                self.end_headers()
                self.wfile.write(b"{}")
                return
            if self.path == "/import":  # brings in a pack, as ./shelf import does
                state.update(running=True, ok=None, step="bringing in", task="import", log=["Bringing in ComfyUI from /srv/ComfyUI"])

                def imported():
                    with open(cfg / "packs.txt", "a") as f:
                        f.write(f"# from your ComfyUI (Some-Pack)\nhttps://github.com/someone/Some-Pack {SHA}\n")
                    state.update(running=False, ok=True, step=None, log=[*state["log"], "  node packs: 1 added"])
                threading.Timer(1.0, imported).start()
                self.send_response(202)
                self.end_headers()
                self.wfile.write(b"{}")
                return
            state.update(running=True, ok=None, step="building", task="build", log=["#1 building the engine"])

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


def main(port: int) -> None:
    import uvicorn

    from tests.fake_comfy import FakeComfy
    from tests.samples import make_demo
    make_demo(TMP / "images")
    old = time.time() - 3600
    for p in (TMP / "images").rglob("*.png"):
        os.utime(p, (old, old))
    fc = FakeComfy(TMP / "images" / ".staging", run_seconds=0.5)  # as the engine: new images land in the staging folder
    fc.paused = True  # jobs stay in the queue: the tests look at them there
    from app import access
    access.leave_open()  # the first visit's question answered (security.spec.ts asks it again)
    thing = {"name": "SN_Thing", "display_name": "Thing", "category": "things", "input": {"required": {"a": ["INT", {"default": 0}]}},
             "output": ["FLOAT"], "output_name": ["FLOAT"], "output_node": False}
    manager_world(lambda packs: fc.installed.update(SN_Thing=thing) if "Some-Nodes" in packs else None)  # built with the pack: its node
    srv = fc.serve()
    from app import jobs, prefs
    from app.context import settings
    for k, v in (("comfy.server.url", f"http://127.0.0.1:{srv.server_address[1]}"), ("library.scan.every_minutes", 0),
                 ("library.scan.min_age", 0), ("gallery.scores.on", False)):
        prefs.put(k, v)
    jobs.run_now("scan", settings)
    from app import db
    db.set_setting(db.connect(), "import_offered", "1")  # answered (start.spec.ts offers it again)
    db.connect().commit()
    uvicorn.run("app.web:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8774)
