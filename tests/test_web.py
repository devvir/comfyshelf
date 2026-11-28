"""API checks. The web module reads its settings at import, so it gets its own folder."""
import os
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp())
os.environ.update(SCAN_DIRS=str(TMP / "images"), APP_DATA_DIR=str(TMP / "data"), MIN_AGE_SECONDS="0", AUTO_SCAN_MINUTES="0")

from fastapi.testclient import TestClient  # noqa: E402

from app import db  # noqa: E402
from tests.samples import make_demo  # noqa: E402


def _wait(c):
    for _ in range(100):
        j = c.get("/api/jobs").json()
        if not j["running"]:
            return j
        time.sleep(0.05)


def test_api_end_to_end():
    make_demo(TMP / "images")
    db._local.__dict__.clear()
    import app.web as web
    db.init(web.settings.db_path)
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan"); j = _wait(c)
        assert j["result"]["new"] == 29
        assert c.get("/api/images", params={"cfg": ["1.3"], "model": ["juggernautXL_ragnarok"]}).json()["total"] == 4
        hashes = [p["hash"] for p in c.get("/api/prompts").json()]
        assert c.put("/api/prompts", json={"hashes": hashes, "alias": "group"}).json()["updated"] == 2
        f = c.get("/api/facets").json()["prompt"]
        assert f == [f[0]] and f[0]["value"] == "alias:group" and f[0]["members"] == 2 and f[0]["count"] == 28
        assert c.get("/api/images", params={"prompt": ["alias:group"]}).json()["total"] == 28
        assert c.get("/api/images", params={"prompt": [hashes[0]]}).json()["total"] < 28
        iid = c.get("/api/images").json()["items"][0]["id"]
        assert c.get(f"/thumb/{iid}").headers["content-type"] == "image/webp"
        c.post("/api/jobs/move", params={"dry_run": True}); j = _wait(c)
        assert j["result"]["planned"] == 28 and "/group/" in j["result"]["plan_preview"][0]["dst"]
