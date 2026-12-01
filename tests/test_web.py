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
    from app import context
    db.init(context.settings.db_path)
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan"); j = _wait(c)
        assert j["result"]["new"] == 29
        assert c.get("/api/images", params={"cfg": ["1.3"], "model": ["juggernautXL_ragnarok"]}).json()["total"] == 4
        hashes = [p["hash"] for p in c.get("/api/prompts").json()]
        assert c.put("/api/prompts", json={"hashes": hashes, "alias": "group"}).json()["updated"] == 2
        c.put("/api/notes", json={"kind": "prompt", "name": hashes[0], "note": " warm light "})
        assert [p["note"] for p in c.get("/api/prompts").json() if p["hash"] == hashes[0]] == ["warm light"]
        assert c.put("/api/notes", json={"kind": "prompt", "name": hashes[0], "note": "x" * 121}).status_code == 422
        c.put("/api/notes", json={"kind": "prompt", "name": hashes[0], "note": ""})
        assert all(p["note"] == "" for p in c.get("/api/prompts").json())
        f = c.get("/api/facets").json()["prompt"]["items"]
        assert f == [f[0]] and f[0]["value"] == "alias:group" and f[0]["members"] == 2 and f[0]["count"] == 28
        assert c.get("/api/images", params={"prompt": ["alias:group"]}).json()["total"] == 28
        assert c.get("/api/images", params={"prompt": [hashes[0]]}).json()["total"] < 28
        iid = c.get("/api/images").json()["items"][0]["id"]
        ids = [x["id"] for x in c.get("/api/images", params={"sort": "old"}).json()["items"][:3]]
        c.post("/api/images/rate", json={"ids": ids[:2], "stars": 4}); c.post("/api/images/rate", json={"ids": ids[2:], "stars": 2})
        assert [x["stars"] for x in c.get("/api/images", params={"sort": "stars"}).json()["items"][:4]] == [4, 4, 2, 0]
        assert c.get("/api/images", params={"stars": ["4"]}).json()["total"] == 2
        assert c.get("/api/images", params={"stars": ["0"]}).json()["total"] == 26
        st = c.get("/api/facets").json()["stars"]["items"]
        assert [(o["label"], o["count"]) for o in st] == [("★★★★", 2), ("★★", 1), ("not rated", 25)]  # with metadata, like every filter
        assert c.post("/api/images/rate", json={"ids": ids[:1], "stars": 6}).status_code == 422
        c.post("/api/images/rate", json={"ids": ids, "stars": 0})
        assert c.get(f"/api/images/{ids[0]}").json()["stars"] == 0
        assert c.get(f"/thumb/{iid}").headers["content-type"] == "image/webp"
        c.post("/api/jobs/move", params={"dry_run": True}); j = _wait(c)
        assert j["result"]["planned"] == 28 and "/group/" in j["result"]["plan_preview"][0]["dst"]


def test_facets_are_short_and_searchable():
    import app.web as web
    from app import context
    db._local.__dict__.clear()
    db.init(context.settings.db_path)
    with TestClient(web.app) as c:
        if c.get("/api/facets").json()["counts"]["total"] == 0:
            make_demo(TMP / "images")
            c.post("/api/jobs/scan"); _wait(c)
        # every image gets its own seed in extra samples, so the seed list is long
        from tests.samples import graph, write_png
        for i in range(20):
            write_png(TMP / "images" / "many" / f"s{i}.png", graph(seed=1000 + i, negative=f"neg {i}"))
        c.post("/api/jobs/scan"); _wait(c)
        f = c.get("/api/facets").json()
        assert f["seed"]["total"] > 8 and len(f["seed"]["items"]) == 8
        assert f["unnamed"] >= 20 and isinstance(f["aliases"], list)
        # a selected value outside the short list is still sent
        f2 = c.get("/api/facets", params={"seed": ["1000"]}).json()
        assert any(o["value"] == 1000 for o in f2["seed"]["items"])
        # server-side search for the "show all" modal
        assert c.get("/api/facets/seed", params={"q": "1019"}).json()["total"] == 1
        assert c.get("/api/facets/prompt", params={"q": "neg 7"}).json()["total"] == 1
        assert c.get("/api/facets/prompt", params={"unnamed": True}).json()["total"] >= 20


def test_list_is_light_and_details_lazy():
    import app.web as web
    from app import context
    with TestClient(web.app) as c:
        it = c.get("/api/images", params={"limit": 5}).json()["items"][0]
        assert "positive" not in it and "graph" not in it
        d = c.get(f"/api/images/{it['id']}").json()
        assert "graph" not in d and d["graph_nodes"] > 0 and "positive" in d
        assert isinstance(c.get(f"/api/images/{it['id']}/graph").json(), dict)


def test_delete_moves_to_trash():
    import app.web as web
    from app import context
    with TestClient(web.app) as c:
        items = c.get("/api/images", params={"limit": 3}).json()["items"]
        before = c.get("/api/images").json()["total"]
        assert c.get(items[0]["thumb"]).headers["cache-control"].endswith("immutable")
        assert c.get(f"/thumb/{items[0]['id']}?v=000000000000").status_code == 404  # another content under this id
        stale = {"id": items[2]["id"], "v": "000000000000"}  # what the page showed is not what's there now
        r = c.post("/api/images/delete", json={"items": [{"id": i["id"], "v": i["v"]} for i in items[:2]] + [stale]}).json()
        assert r["trashed"] == 2 and r["changed"] == 1 and r["trash"].startswith(".trash/")
        assert c.get("/api/images").json()["total"] == before - 2
        assert len(list((TMP / "images" / ".trash").rglob("*.png"))) == 2
        # the scanner ignores the trash folder
        c.post("/api/jobs/scan"); j = _wait(c)
        assert j["result"]["new"] == 0
        # a new image never takes the id of a deleted one (its thumbnail may be cached under that id)
        top = max(i["id"] for i in c.get("/api/images", params={"limit": 1000}).json()["items"])
        last = next(i for i in c.get("/api/images", params={"limit": 1000}).json()["items"] if i["id"] == top)
        c.post("/api/images/delete", json={"items": [{"id": top, "v": last["v"]}]})
        from tests.samples import graph, write_png
        write_png(TMP / "images" / "after_delete.png", graph(seed=4242))
        c.post("/api/jobs/scan"); _wait(c)
        assert max(i["id"] for i in c.get("/api/images", params={"limit": 1000}).json()["items"]) > top


def test_generate_and_preview_endpoints():
    import app.web as web
    from app import context
    from app import comfy
    from tests.fake_comfy import FakeComfy
    fc = FakeComfy(TMP / "images" / "output", run_seconds=0.05)
    srv = fc.serve()
    context.comfy_client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    try:
        with TestClient(web.app) as c:
            assert c.get("/api/comfy/preview").status_code == 204  # enabled, nothing yet
            it = c.get("/api/images", params={"meta": "with", "limit": 1}).json()["items"][0]
            t = c.get("/api/gen/template", params={"image": it["id"]}).json()
            assert t["comfy"]["ok"] and t["seed"] == it["seed"]
            assert c.get("/api/gen/template", params={"prompt": it["prompt_hash"]}).status_code == 200
            body = {"image_id": it["id"], "seed_mode": "list", "seed_spec": f"{it['seed']}, 11, 12"}
            p = c.post("/api/gen/plan", json=body).json()
            assert p["send"] == 2 and p["exist"] == 1
            r = c.post("/api/gen/submit", json=body).json()
            assert r["sent"] == 2
            assert c.post("/api/gen/plan", json=body).json()["queued"] == 2
            for _ in range(100):
                s = c.get("/api/comfy/status").json()
                if s["ours"] == 0:
                    break
                time.sleep(0.05)
            assert s["ok"]
            _wait(c)  # the status call started a scan for the finished jobs
            assert c.post("/api/gen/plan", json=body).json()["exist"] == 3
            pv = c.get("/api/comfy/preview")
            assert pv.status_code == 200 and pv.headers["content-type"] == "image/png" and pv.headers["x-refresh-ms"] == "1000"
            assert c.get("/api/comfy/preview", headers={"if-none-match": pv.headers["etag"]}).status_code == 304
            fc.preview_enabled = False
            assert "publish_last_preview" in c.get("/api/comfy/preview").json()["detail"]
            assert c.post("/api/gen/plan", json={**body, "seed_spec": "1-x"}).status_code == 400
    finally:
        srv.shutdown()


def test_exact_prompt_inside_a_group_stays_selectable():
    import app.web as web
    from app import context
    with TestClient(web.app) as c:
        hashes = [p["hash"] for p in c.get("/api/prompts").json()]
        c.put("/api/prompts", json={"hashes": hashes, "alias": "grp"})
        f = c.get("/api/facets", params={"prompt": [hashes[0]]}).json()["prompt"]["items"]
        exact = [o for o in f if o.get("exact")]
        assert len(exact) == 1 and exact[0]["value"] == hashes[0] and exact[0]["alias"] == "grp"
        assert c.get("/api/images", params={"prompt": [hashes[0]]}).json()["total"] == exact[0]["count"]


def test_prompt_counts_and_focus():
    import app.web as web
    from app import context
    with TestClient(web.app) as c:
        pc = c.get("/api/prompt-nav", params={"meta": "with", "q": "man"}).json()
        assert pc and all(p["count"] >= 1 for p in pc)
        top = pc[0]
        assert c.get("/api/images", params={"meta": "with", "q": "man", "focus": top["hash"]}).json()["total"] == top["count"]
        by_model = c.get("/api/prompt-nav", params={"meta": "with", "axis": "model"}).json()
        rows = [p["span"] for p in by_model]
        assert rows == sorted(rows, key=lambda r: r < 2) and max(rows) >= 2  # 2+ models first


def test_live_task_over_websocket():
    """Tasks sent from here: node, step x/y and previews come from ComfyUI's websocket."""
    import app.web as web
    from app import comfy, context
    from app.monitor import Monitor
    from tests.fake_comfy import FakeComfy
    fc = FakeComfy(TMP / "images" / "output", run_seconds=1.6)
    srv, ws = fc.serve(), fc.serve_ws()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    context.comfy_client = comfy.Client(url, client_id="shelf-test")
    context.monitor = Monitor(url, "shelf-test", ws_url=f"ws://127.0.0.1:{ws.socket.getsockname()[1]}/ws")
    try:
        with TestClient(web.app) as c:
            for _ in range(50):
                if context.monitor.connected:
                    break
                time.sleep(0.05)
            it = c.get("/api/images", params={"meta": "with", "limit": 1}).json()["items"][0]
            assert c.post("/api/gen/submit", json={"image_id": it["id"], "seed_mode": "list", "seed_spec": "777"}).json()["sent"] == 1
            prog = None
            for _ in range(100):
                s = c.get("/api/comfy/status").json()
                prog = (s.get("live") or {}).get("progress")
                if prog and prog["value"] >= 2:
                    break
                time.sleep(0.05)
            assert s["task"]["running"] and s["task"]["ours"] and s["task"]["seed"] == 777 and s["task"]["model"]
            assert prog["max"] == 8 and prog["node_title"].startswith("KSampler") and prog["sec_per_step"] and prog["left"] is not None
            pv = c.get("/api/comfy/preview")
            assert pv.status_code == 200 and pv.headers["etag"].startswith('"ws-') and pv.headers["content-type"] == "image/png"
            for _ in range(100):
                s = c.get("/api/comfy/status").json()
                if not s["task"]["running"]:
                    break
                time.sleep(0.05)
            assert s["task"]["seed"] == 777 and not s["live"]["progress"]  # the last task stays on show
            assert c.get("/api/comfy/preview").headers["etag"].startswith('"ws-')  # with its final frame
    finally:
        srv.shutdown(); ws.shutdown(); context.monitor.stop()
