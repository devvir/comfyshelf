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
os.environ.update(SCAN_DIRS=str(TMP / "images"), APP_DATA_DIR=str(TMP / "data"), COMFYSHELF_STRICT_API="1")


def main(port: int) -> None:
    import uvicorn

    from tests.fake_comfy import FakeComfy
    from tests.samples import make_demo
    make_demo(TMP / "images")
    old = time.time() - 3600
    for p in (TMP / "images").rglob("*.png"):
        os.utime(p, (old, old))
    fc = FakeComfy(TMP / "images" / "output", run_seconds=0.5)
    fc.paused = True  # jobs stay in the queue: the tests look at them there
    srv = fc.serve()
    from app import jobs, prefs
    from app.context import settings
    for k, v in (("comfy.server.url", f"http://127.0.0.1:{srv.server_address[1]}"), ("library.scan.every_minutes", 0),
                 ("library.scan.min_age", 0), ("gallery.scores.on", False)):
        prefs.put(k, v)
    jobs.run_now("scan", settings)
    uvicorn.run("app.web:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8774)
