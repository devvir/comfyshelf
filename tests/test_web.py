"""API checks."""
import json
import os
import time
from pathlib import Path

TMP = Path(os.environ["SCAN_DIRS"]).parent  # the run's own folders (tests/conftest.py)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db, prefs  # noqa: E402
from tests.asking import ask  # noqa: E402
from tests.samples import label, make_demo  # noqa: E402


PATIENT = 1200  # looks of a wait that ends as soon as what it waits for is there: a minute or more on a busy machine


def _until(there, seconds: float = 60) -> bool:
    """Whether it comes true (what the background does has no moment of its own)."""
    end = time.monotonic() + seconds
    while not there():
        if time.monotonic() > end:
            return False
        time.sleep(0.05)
    return True


def _wait(c):
    for _ in range(PATIENT):
        j = c.get("/api/jobs").json()
        if not j["running"]:
            return j
        time.sleep(0.05)
    raise AssertionError("the scan did not finish")


LIBRARY: dict = {}


@pytest.fixture(scope="module", autouse=True)
def library():
    """The demo library, scanned once: every test here can run alone."""
    make_demo(TMP / "images")
    db._local.__dict__.clear()
    import app.web as web
    from app import context, events
    db.init(context.settings.db_path)
    prefs.forget()
    for k, v in (("library.scan.min_age", 0), ("library.scan.every_minutes", 0), ("gallery.scores.on", False)):  # scored by hand below, with a stand-in scorer
        prefs.put(k, v)
    heard: list = []
    listen = events.on("image.arrived")(lambda e: heard.append(e))
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan")
        LIBRARY.update(scan=_wait(c), heard=heard)
        events.drain()
    events._listeners["image.arrived"].remove(listen)


def test_api_end_to_end():
    import app.web as web
    j, heard = LIBRARY["scan"], LIBRARY["heard"]
    with TestClient(web.app) as c:
        assert j["result"]["new"] == 29, j
        assert len(heard) == 29 and all(e.profile == 0 and e.data["id"] and e.data["sha"] for e in heard), heard[:2]
        assert c.get("/api/images", params={"cfg": ["1.3"], "model": ["juggernautXL_ragnarok"]}).json()["total"] == 4
        hashes = [p["hash"] for p in c.get("/api/prompts").json()]
        assert c.put("/api/prompts", json={"hashes": hashes, "alias": "group"}).json()["updated"] == 2
        c.put("/api/notes", json={"kind": "prompt", "name": hashes[0], "note": " warm light "})
        assert [p["note"] for p in c.get("/api/prompts").json() if p["hash"] == hashes[0]] == ["warm light"]
        assert c.put("/api/notes", json={"kind": "prompt", "name": hashes[0], "note": "x" * 121}).status_code == 422
        c.put("/api/notes", json={"kind": "prompt", "name": hashes[0], "note": ""})
        assert all(p["note"] == "" for p in c.get("/api/prompts").json())
        f = c.get("/api/facets").json()["values"]["prompt"]["items"]
        assert f == [f[0]] and f[0]["value"] == "alias:group" and f[0]["members"] == 2 and f[0]["count"] == 28
        assert c.get("/api/images", params={"prompt": ["alias:group"]}).json()["total"] == 28
        assert c.get("/api/images", params={"prompt": [hashes[0]]}).json()["total"] < 28
        iid = c.get("/api/images").json()["items"][0]["id"]
        ids = [x["id"] for x in c.get("/api/images", params={"sort": "old"}).json()["items"][:3]]
        c.post("/api/images/rate", json={"ids": ids[:2], "stars": 4}); c.post("/api/images/rate", json={"ids": ids[2:], "stars": 2})
        assert [x["stars"] for x in c.get("/api/images", params={"sort": "stars"}).json()["items"][:4]] == [4, 4, 2, 0]
        assert c.get("/api/images", params={"stars": ["4"]}).json()["total"] == 2
        assert c.get("/api/images", params={"stars": ["0"]}).json()["total"] == 26
        st = c.get("/api/facets").json()["values"]["stars"]["items"]
        assert [(o["label"], o["count"]) for o in st] == [("★★★★", 2), ("★★", 1), ("none", 25)]  # with metadata, like every filter
        # cards just changed, as they are now, and which no longer match the filters (the gallery dims those)
        c.post("/api/images/rate", json={"ids": ids[:1], "stars": 1})
        st = c.post("/api/images/still", params={"stars": ["4", "2"]}, json={"ids": ids}).json()
        assert {x["id"]: x["stars"] for x in st["items"]} == {ids[0]: 1, ids[1]: 4, ids[2]: 2} and st["out"] == [ids[0]]
        assert c.post("/api/images/still", json={}).json() == {"items": [], "out": []}
        assert c.post("/api/images/rate", json={"ids": ids[:1], "stars": 6}).status_code == 422
        c.post("/api/images/rate", json={"ids": ids, "stars": 0})
        assert c.get(f"/api/images/{ids[0]}").json()["stars"] == 0
        _scores(c, ids)
        _prefs(c, ids)
        _seeds(c)
        _categories(c)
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
        assert f["values"]["seed"]["total"] > 6 and len(f["values"]["seed"]["items"]) == 6
        assert f["unnamed"] >= 20 and isinstance(f["aliases"], list)
        # a selected value outside the short list is still sent
        f2 = c.get("/api/facets", params={"seed": ["1000"]}).json()
        assert any(o["value"] == 1000 for o in f2["values"]["seed"]["items"])
        # server-side search for the "show all" modal
        assert c.get("/api/facets/seed", params={"q": "1019"}).json()["total"] == 1
        assert c.get("/api/facets/prompt", params={"q": "neg 7"}).json()["total"] == 1
        assert c.get("/api/facets/prompt", params={"unnamed": True}).json()["total"] >= 20


def test_list_is_light_and_details_lazy():
    import app.web as web
    with TestClient(web.app) as c:
        items = c.get("/api/images", params={"limit": 50}).json()["items"]
        assert all("positive" not in it and "graph" not in it for it in items)
        details = (c.get(f"/api/images/{it['id']}").json() for it in items)
        d = next(d for d in details if d["graph_nodes"])  # one made by ComfyUI, whatever earlier tests left on top
        it = d
        assert "graph" not in d and d["graph_nodes"] > 0 and "positive" in d
        assert isinstance(c.get(f"/api/images/{it['id']}/graph").json(), dict)


def test_delete_moves_to_trash():
    import app.web as web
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
        # in the trash: the gallery's Trash view lists them (when deleted, same ids); nothing else counts them
        trash = c.get("/api/images", params={"meta": "trash"}).json()
        assert {i["id"] for i in trash["items"]} == {i["id"] for i in items[:2]} and all(i["trashed"] for i in trash["items"])
        assert c.get(trash["items"][0]["thumb"]).status_code == 200  # still viewable there
        assert c.get("/api/facets").json()["counts"]["total"] == before - 2
        # restored: back where it was, in the gallery again; deleted for good: gone
        assert c.post("/api/images/restore", json={"ids": [items[0]["id"]]}).json() == {"restored": 1, "gone": 0}
        assert c.get("/api/images").json()["total"] == before - 1 and len(list((TMP / "images" / ".trash").rglob("*.png"))) == 1
        assert Path(c.get(f"/api/images/{items[0]['id']}").json()["path"]).name == Path(items[0]["path"]).name
        gone_h = c.get(f"/api/images/{items[1]['id']}").json()["prompt_hash"]
        last = not db.connect().execute("SELECT 1 FROM images WHERE prompt_hash = ? AND id != ?", (gone_h, items[1]["id"])).fetchone()
        db.connect().execute("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (0, 'tags', 'prompt', ?, 'kept?', 0)", (gone_h,)); db.connect().commit()
        assert c.post("/api/images/destroy", json={"all": True}).json()["destroyed"] == 1
        # its prompt's values (and the prompt) went with its last image; a prompt with images left keeps them
        kept = db.connect().execute("SELECT COUNT(*) FROM attribute_values WHERE kind = 'prompt' AND target = ?", (gone_h,)).fetchone()[0]
        assert (kept == 0) == last
        assert c.get("/api/images", params={"meta": "trash"}).json()["total"] == 0 and not list((TMP / "images" / ".trash").rglob("*"))
        # a file in the trash folder the database doesn't know (deleted by an earlier version): a full scan takes it in
        from tests.samples import graph, write_png
        old = TMP / "images" / ".trash" / "20261129-013950"
        old.mkdir(parents=True)
        write_png(old / "orphan.png", graph(seed=777))
        c.post("/api/jobs/scan"); j = _wait(c)
        assert j["result"]["adopted"] == 1
        t = c.get("/api/images", params={"meta": "trash"}).json()
        assert t["total"] == 1 and t["items"][0]["seed"] == 777 and abs(t["items"][0]["trashed"] - time.mktime((2026, 11, 29, 1, 39, 50, 0, 0, -1))) < 1
        assert c.post("/api/images/restore", json={"all": True}).json()["restored"] == 1  # no origin: to the staging folder
        assert (TMP / "images" / ".staging" / "orphan.png").exists()
        c.post("/api/images/delete", json={"items": [{"id": t["items"][0]["id"], "v": t["items"][0]["v"]}]})
        c.post("/api/images/destroy", json={"all": True})
        # made between two days: the filter
        made = c.get("/api/images", params={"made": "2000-01-01..2000-01-02"}).json()["total"]
        assert made == 0 and c.get("/api/images", params={"made": "bad"}).status_code == 400
        # a new image never takes the id of a deleted one (its thumbnail may be cached under that id)
        top = max(i["id"] for i in c.get("/api/images", params={"limit": 1000}).json()["items"])
        last = next(i for i in c.get("/api/images", params={"limit": 1000}).json()["items"] if i["id"] == top)
        c.post("/api/images/delete", json={"items": [{"id": top, "v": last["v"]}]})
        from tests.samples import graph, write_png
        write_png(TMP / "images" / "after_delete.png", graph(seed=4242))
        c.post("/api/jobs/scan"); _wait(c)
        assert max(i["id"] for i in c.get("/api/images", params={"limit": 1000}).json()["items"]) > top


def _queued(n: int) -> list[dict]:
    """The last n jobs put in the queue (their graphs), oldest first."""
    rows = db.connect().execute("SELECT graph FROM queue ORDER BY created_at DESC, position DESC LIMIT ?", (n,)).fetchall()
    return [json.loads(r[0]) for r in rows][::-1]


def _fresh_queue():
    """The queue emptied (the database is shared by these tests; each fake engine starts empty)."""
    from app import jobqueue
    c = db.connect()
    c.execute("DELETE FROM queue")
    jobqueue.set_paused(c, False)
    c.commit()


def test_generate_and_preview_endpoints():
    _fresh_queue()
    import app.web as web
    from app import context
    from app import comfy
    from tests.fake_comfy import FakeComfy
    fc = FakeComfy(TMP / "images" / ".staging", run_seconds=0.05)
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
            # queueing is a write to the queue: the request never asks the engine anything. Here the engine takes
            # seconds to answer anything at all, and the jobs are queued at once all the same
            import threading
            asked, real = [], context.comfy_client._req

            def slow(*a, **kw):
                asked.append(threading.current_thread().name)
                if a[:2] != ("GET", "/object_info"):
                    time.sleep(1.5)
                return real(*a, **kw)
            context.comfy_client._req = slow
            try:
                del asked[:]
                t0 = time.time()
                r = c.post("/api/gen/submit", json=body).json()
                took = time.time() - t0
            finally:
                context.comfy_client._req = real
            assert r["sent"] == 2 and took < 1.0, took
            assert c.post("/api/gen/plan", json=body).json()["queued"] == 2
            # from nothing (a prompt brought from elsewhere): a plain workflow with a model the engine has
            assert c.get("/api/gen/template").status_code == 400
            b = c.get("/api/gen/template", params={"blank": True}).json()
            assert b["image_id"] is None and b["task_id"] is None and b["model"] and b["prompt"]["editable"] and b["resizable"] and b["seedable"]
            blank = {"blank": True, "model": b["model"], "workflow": b["workflow"], "prompt": {"positive": "a quiet cafe", "negative": ""}, "size": [832, 1216],
                     "settings": {"steps": 28}, "seed_mode": "list", "seed_spec": "7"}
            assert c.post("/api/gen/plan", json=blank).json()["send"] == 1  # queued for real in the browser tests (explore.spec.ts)
            for _ in range(PATIENT):
                s = c.get("/api/comfy/status").json()
                if s["ours"] == 0:
                    break
                time.sleep(0.05)
            assert s["ok"]
            def made():
                c.post("/api/jobs/watch"); _wait(c)  # what the jobs made, indexed and filed now (not whenever the watch comes by)
                return c.post("/api/gen/plan", json=body).json()["exist"] == 3
            assert _until(made)
            pv = c.get("/api/comfy/preview")
            assert pv.status_code == 200 and pv.headers["content-type"] == "image/png" and pv.headers["x-refresh-ms"] == "1000"
            assert c.get("/api/comfy/preview", headers={"if-none-match": pv.headers["etag"]}).status_code == 304
            fc.preview_enabled = False
            assert c.get("/api/comfy/preview").status_code == 204  # no bleh: nothing to show, no complaint
            assert c.post("/api/gen/plan", json={**body, "seed_spec": "1-x"}).status_code == 400
            _batch(c, fc)
            _enhance(c, fc, it)
            _auto(c, fc, it)
            _inherit(c, _files(c)[:2])  # moves files: last
            _follow(c, fc, _files(c)[0])
            _twice(c, fc, _files(c)[0])
    finally:
        srv.shutdown()


def _batch(c, fc):
    ids = _files(c)[:3]
    same = c.post("/api/gen/plan", json={"image_ids": ids, "seed_mode": "same"}).json()
    assert same["images"] == 3 and same["send"] + same["queued"] == 0 and same["exist"] == 3  # each one's own seed: they exist
    body = {"image_ids": ids + [999999], "seed_mode": "random", "count": 2, "settings": {"steps": 5}}
    p = c.post("/api/gen/plan", json=body).json()
    assert p["send"] == 6 and p["failed"] == 1 and p["reasons"] == ["This file has no ComfyUI workflow."]
    n = len(fc.received)
    r = ask(c, "/api/gen/submit", body)
    assert r["sent"] == 6 and len(fc.received) <= n + 1  # queued here; the engine is handed one at a time
    # each job, read as its image-to-be, carries the job's signature (kept from when it was sent): the same as its graph's
    from app import waiting, workflow as _wf
    conn = db.connect()
    rows = conn.execute("SELECT id, gen_sig FROM %s WHERE sha256 IN (%s)" % (waiting.table(conn), ",".join("?" * 6)), ["job-" + p for p in r["prompt_ids"]]).fetchall()
    sigs = [(x["gen_sig"], waiting.graph(conn, x["id"])) for x in rows]
    assert len(rows) >= 5 and all(sig == _wf.signature(json.loads(g)) for sig, g in sigs if g)  # (one may be running by now: no longer waiting)
    graphs = [json.loads(g[0]) for g in db.connect().execute("SELECT graph FROM queue WHERE id IN (%s)" % ",".join("?" * 6), r["prompt_ids"])]
    steps = {x["inputs"]["steps"] for g in graphs for x in g.values() if x["class_type"].startswith("KSampler") and "steps" in x["inputs"]}
    assert len(graphs) == 6 and steps == {5}, [{k: v["class_type"] for k, v in g.items()} for g in graphs][:1]  # set for all
    # what they have in common: a field's value when all have the same, else None
    com = c.post("/api/gen/common", json={"image_ids": ids}).json()
    assert com["images"] == 3 and set(com["prompt"]) == {"positive", "g", "l", "negative"} and "steps" in com["settings"]
    rows = {r["id"]: r for r in (c.get(f"/api/images/{i}").json() for i in ids)}
    assert com["seed"] == (rows[ids[0]]["seed"] if len({r["seed"] for r in rows.values()}) == 1 else None)
    one = c.post("/api/gen/common", json={"image_ids": ids[:1]}).json()
    typed = c.get("/api/gen/template", params={"image": ids[0]}).json()["prompt"]["positive"]
    assert one["seed"] == rows[ids[0]]["seed"] and one["prompt"]["positive"] == typed and rows[ids[0]]["positive"].endswith(typed)
    # two images making the same jobs count them once (here: the same image twice, seeds 1-3)
    twice = c.post("/api/gen/plan", json={"image_ids": [ids[0], ids[0]], "seed_mode": "list", "seed_spec": "1-3"}).json()
    once = c.post("/api/gen/plan", json={"image_ids": [ids[0]], "seed_mode": "list", "seed_spec": "1-3"}).json()
    assert (twice["send"], twice["exist"], twice["queued"]) == (once["send"], once["exist"], once["queued"]) and once["send"] + once["exist"] + once["queued"] == 3
    # text added before and after each one's own prompt, a negative and a size set for all: as if each were opened alone
    two = ids[:2]
    r2 = ask(c, "/api/gen/submit", {"image_ids": two, "seed_mode": "same", "prompt_add": {"positive": {"before": "masterpiece", "after": "golden hour"}},
                                        "prompt": {"negative": "blurry"}, "size": [640, 512]})
    assert r2["sent"] == 2, r2
    for pid, iid in zip(r2["prompt_ids"], two):
        g = json.loads(db.connect().execute("SELECT graph FROM queue WHERE id = ?", (pid,)).fetchone()[0])
        from app import comfymeta
        made = comfymeta.parse_graph(g)
        words = c.get("/api/gen/template", params={"image": iid}).json()["prompt"]["positive"]  # as typed (a fixed part before it stays)
        assert made["positive"].endswith(f"masterpiece, {words}, golden hour") and made["positive"].count(words) == 1 and made["negative"] == "blurry", made
        assert any(n["inputs"].get("width") == 640 and n["inputs"].get("height") == 512 for n in g.values())
    # one image, its prompt edited: the words typed are replaced, a fixed part joined before them stays once
    r3 = c.post("/api/gen/submit", json={"image_id": ids[2], "seed_mode": "same", "prompt": {"positive": typed + ", rain", "negative": ""}}).json()
    made = comfymeta.parse_graph(json.loads(db.connect().execute("SELECT graph FROM queue WHERE id = ?", (r3["prompt_ids"][0],)).fetchone()[0]))
    assert made["positive"].endswith(typed + ", rain") and made["positive"].count(typed) == 1, made["positive"]
    from app.generate import joined
    assert joined("a,", "b") == "a, b" and joined("", "b") == "b" and joined("a", " ,b") == "a ,b"
    fc.paused = True  # jobs as templates, while they wait
    try:
        tasks = r["prompt_ids"][:2] + ["gone"]
        q = c.post("/api/gen/plan", json={"task_ids": tasks, "seed_mode": "random", "count": 1}).json()
        assert q["send"] == 2 and q["failed"] == 1 and q["reasons"] == ["That job is no longer in the queue."]
    finally:
        fc.paused = False


def comfymeta_hash(g: dict) -> str:
    from app import comfymeta
    return comfymeta.parse_graph(g)["prompt_hash"]


def _files(c):
    """The gallery's images with a file (an image being generated has none yet), newest first."""
    return [x["id"] for x in c.get("/api/images", params={"meta": "with", "limit": 1000}).json()["items"] if not x.get("making")]


def _twice(c, fc, iid):
    """The same jobs asked for twice, from an image and then from one of its queued jobs: the second time they are
    skipped as queued; any that got in anyway are marked as repeats."""
    fc.paused = True
    try:
        first = c.post("/api/gen/submit", json={"image_id": iid, "seed_mode": "list", "seed_spec": "8801-8803"}).json()
        assert first["sent"] == 3, first
        again = c.post("/api/gen/submit", json={"task_id": first["prompt_ids"][0], "seed_mode": "list", "seed_spec": "8801-8803"}).json()
        assert again["sent"] == 0 and again["skipped"] == 3, again
        # one written another way (a number as 1.0, the nodes numbered otherwise) that got in anyway: a repeat
        from app import jobqueue
        g = jobqueue.graph_of(db.connect(), first["prompt_ids"][-1])
        renum = {k: str(int(k) + 500) for k in g}
        def moved(v):
            return [renum[v[0]], v[1]] if isinstance(v, list) and len(v) == 2 and v[0] in renum else (float(v) if type(v) is int else v)
        twin = jobqueue.add(db.connect(), {renum[k]: {**n, "inputs": {i: moved(v) for i, v in n["inputs"].items()}} for k, n in g.items()})
        snap = c.get("/api/queue").json()
        assert snap["repeats"] >= 1 and next(j for j in snap["pending"] if j["id"] == twin)["dup_of"] == first["prompt_ids"][-1]
        assert c.post("/api/queue/cancel_duplicates").json()["cancelled"] >= 1  # Remove duplicates: the server finds them
        assert twin not in c.get("/api/queue/ids").json()["ids"] and first["prompt_ids"][-1] in c.get("/api/queue/ids").json()["ids"]
    finally:
        fc.paused = False


def _prompt_of(pid):
    """A queued job's prompt's collection and tags."""
    from app import generate, jobqueue, labels as labels_mod, users as users_mod
    from app.attributes import storage
    k = db.connect()
    h = generate.prompt_hash_of(jobqueue.graph_of(k, pid) or {})
    return labels_mod.prompt_collection(k, users_mod.ROOT_PROFILE, h), storage.prompt_values(k, "tags", users_mod.ROOT_PROFILE, h)


def _carried(pids):
    """What queued jobs carry of their own (nothing set on the prompt: that is the prompt's)."""
    from app import jobvalues
    return [jobvalues.of(db.connect(), p) or None for p in pids]


def _inherit(c, two):
    """A New task's jobs carry nothing set on the prompt: a new prompt (edited) takes its source image's values (each
    its own in a batch); a value chosen in New task is the jobs' prompts'; one set to none takes the prompt's away."""
    a, b = two
    assert label(c, images=[a], collection="inherit/one", tags=["red"]).status_code < 300
    assert label(c, images=[b], collection="inherit/two").status_code < 300
    assert c.get("/api/gen/template", params={"image": a}).json()["attributes"] == {"collection": "inherit/one", "tags": ["red"]}
    assert c.post("/api/gen/common", json={"image_ids": two}).json()["attributes"] == {"collection": None, "tags": None}  # they differ
    assert c.post("/api/gen/common", json={"image_ids": [a, a]}).json()["attributes"] == {"collection": "inherit/one", "tags": ["red"]}
    edit = lambda w: {"seed_mode": "same", "prompt_add": {"positive": {"after": w}}}  # noqa: E731 - each its own seed: two jobs
    r = ask(c, "/api/gen/submit", {"image_ids": two, **edit("inherited")})
    assert _carried(r["prompt_ids"]) == [None, None]
    same = len({c.get(f"/api/images/{x}").json()["prompt_hash"] for x in two}) == 1  # one prompt: one new prompt, the first source's values
    assert [_prompt_of(p) for p in r["prompt_ids"]] == [("inherit/one", ["red"]), ("inherit/one", ["red"]) if same else ("inherit/two", [])]
    r = ask(c, "/api/gen/submit", {"image_ids": two, **edit("changed"), "attributes": {"tags": ["blue"], "collection": ""}})
    assert [_prompt_of(p) for p in r["prompt_ids"]] == [(None, ["blue"]), (None, ["blue"])] and _carried(r["prompt_ids"]) == [None, None]
    # its own prompt kept: the prompt takes the source's where it has none, and New task shows what the images get
    from app import labels as labels_mod, users as users_mod
    h = c.get(f"/api/images/{a}").json()["prompt_hash"]
    labels_mod.set_prompts(db.connect(), [h], None, [], profile=users_mod.ROOT_PROFILE); db.connect().commit()
    assert c.get("/api/gen/template", params={"image": a}).json()["attributes"] == {"collection": "inherit/one", "tags": ["red"]}
    r = c.post("/api/gen/submit", json={"image_id": a, "seed_mode": "list", "seed_spec": "4244"}).json()
    assert _prompt_of(r["prompt_ids"][0]) == ("inherit/one", ["red"]) and _carried(r["prompt_ids"]) == [None]
    assert c.get("/api/gen/template", params={"task": r["prompt_ids"][0]}).json()["attributes"] == {"collection": "inherit/one", "tags": ["red"]}  # from the job too
    # an edited prompt that is another prompt already, with a collection of its own: the plan says so (New task asks)
    others = [x for x in c.get("/api/images", params={"limit": 200, "meta": "with"}).json()["items"] if x["prompt_hash"] not in (h, None) and not x.get("making")]
    if others:
        o = c.get(f"/api/images/{others[0]['id']}").json()
        labels_mod.set_prompts(db.connect(), [o["prompt_hash"]], "other/one", profile=users_mod.ROOT_PROFILE); db.connect().commit()
        tpl = c.get("/api/gen/template", params={"image": a}).json()["prompt"]
        if tpl["kind"] == "text":
            theirs = c.get("/api/gen/template", params={"image": o["id"]}).json()["prompt"]  # the words typed, as New task shows them
            plan = c.post("/api/gen/plan", json={"image_id": a, "seed_mode": "list", "seed_spec": "99",
                                                 "prompt": {"positive": theirs["positive"], "negative": theirs["negative"]}}).json()
            assert plan["prompt_now"] and plan["prompt_now"]["attrs"]["collection"] == "other/one" and plan["prompt_now"]["images"] >= 1, plan
        assert c.post("/api/gen/plan", json={"image_id": a, "seed_mode": "list", "seed_spec": "99"}).json()["prompt_now"] is None  # its own prompt
    # a job queued before that: the upgrade gives its prompt the source's
    labels_mod.set_prompts(db.connect(), [h], None, [], profile=users_mod.ROOT_PROFILE); db.connect().commit()
    from app.migrations import steps
    k = db.connect(); steps()[27](k); k.commit()  # migration 28
    assert _prompt_of(r["prompt_ids"][0]) == ("inherit/one", ["red"])
    # that job: in a gallery filtered by its collection, as the image it will be; left out when asked
    from app import placeholders
    pid = r["prompt_ids"][0]
    placeholders.sync(db.connect())
    got = c.get("/api/images", params={"coll": "inherit/one", "sort": "new", "queued": "1"})
    assert got.status_code == 200 and any(x.get("making") == pid for x in got.json()["items"]), got.text[:500]
    assert not any(x.get("making") == pid for x in c.get("/api/images", params={"coll": "inherit/one"}).json()["items"])  # waiting: shown when asked
    assert label(c, images=two, collection=None, inherit=["collection", "tags"]).status_code < 300


def _follow(c, fc, iid):
    """A job's collection is its prompt's: renamed, moved or changed in New task, the queue and the images follow.
    A job queued before this carries its own: the upgrade gives it to the prompt (when it has none) and drops it."""
    h = c.get(f"/api/images/{iid}").json()["prompt_hash"]
    found = lambda q: {j["id"] for j in c.get("/api/queue", params={"q": q}).json()["pending"]} | (  # noqa: E731
        {r["id"] for r in c.get("/api/queue", params={"q": q}).json()["running"]})
    assert c.put("/api/prompts", json={"hashes": [h], "alias": "follow/old"}).status_code < 300
    fc.paused = True
    try:
        pid = c.post("/api/gen/submit", json={"image_id": iid, "seed_mode": "list", "seed_spec": "4246"}).json()["prompt_ids"][0]
        assert _carried([pid]) == [None]
        assert c.put("/api/prompts", json={"hashes": [h], "alias": "moved/new"}).status_code < 300
        assert pid in found("moved/new") and pid not in found("follow/old")
        mine = c.post("/api/gen/submit", json={"image_id": iid, "seed_mode": "list", "seed_spec": "4247", "attributes": {"collection": "mine/own"}}).json()["prompt_ids"][0]
        assert _carried([mine]) == [None] and {pid, mine} <= found("mine/own")  # chosen in New task: the prompt's, for every job of it
        assert c.get(f"/api/images/{iid}").json()["collection"] == "mine/own"  # and its images
        assert c.put("/api/prompt-categories", json={"old": "mine", "new": "yours"}).status_code < 300
        assert {pid, mine} <= found("yours/own")
        assert pid in found("yours/own")
    finally:
        fc.paused = False
    for _ in range(PATIENT):
        if c.get("/api/comfy/status").json()["ours"] == 0:
            break
        time.sleep(0.05)
    c.post("/api/jobs/watch"); _wait(c)
    assert c.get("/api/images", params={"coll": "yours/own", "limit": 200}).json()["total"] >= 2  # the source and the new images


def _inputs() -> set[str]:
    """The pictures the waiting jobs take to the engine (by their name there)."""
    return {name for (raw,) in db.connect().execute("SELECT inputs FROM queue WHERE state = 'waiting' AND inputs IS NOT NULL")
            for _, name in json.loads(raw)}


def _enhance(c, fc, it):
    t = c.get("/api/enhance/face", params={"image": it["id"]}).json()
    assert t["missing"] == [] and t["steps"][0]["detectors"] == ["bbox/face_yolov8m.pt"] and t["steps"][0]["denoise"] == 0.3 and t["seed"] == it["seed"]
    assert [st["step"] for st in c.get("/api/enhance/all", params={"image": it["id"]}).json()["steps"]] == ["face", "hands", "people", "textures"]
    fc.impact, fc.upscalers = False, []
    assert [m["name"] for m in c.get("/api/enhance/face", params={"image": it["id"]}).json()["missing"]] == \
        ["ComfyUI Impact Pack", "ComfyUI Impact Subpack", "face_yolov8m.pt"]
    up = c.get("/api/enhance/textures", params={"image": it["id"]}).json()["missing"]
    assert [m["name"] for m in up] == ["4x-UltraSharp"] and up[0]["optional"]  # it works without: a plain resize
    assert c.post("/api/enhance", json={"keep_original": True, "image_ids": [it["id"]], "kind": "face"}).status_code == 400
    fc.impact = True
    r = c.post("/api/enhance", json={"keep_original": True, "image_ids": [it["id"]], "kind": "face", "steps": {"face": {"add": "detailed eyes"}}}).json()
    assert r["sent"] == 1 and len(_inputs()) == 1 and not fc.uploads, r  # its picture goes with the job, when it is handed over
    assert c.post("/api/enhance", json={"keep_original": True, "image_ids": [it["id"]], "kind": "face", "steps": {"face": {"add": "detailed eyes"}}}).json()["skipped"] == 1
    shown = {"ids": _files(c)}  # files: an image being generated has none yet
    ids = shown["ids"][:3]
    r = ask(c, "/api/enhance", {"keep_original": True, "image_ids": ids, "kind": "textures", "seed": 5})
    assert r["sent"] == 3 and r["failed"] == 0 and len(_inputs()) == len({it["id"], *ids})  # one picture per image
    seeds = [n["inputs"]["seed"] for g in _queued(3) for n in g.values() if n["class_type"] == "KSampler"]
    assert len(seeds) == 3 and 5 not in seeds  # a batch: each image's own seed
    assert c.put("/api/prefs", json={"key": "enhance.model.model", "value": "sdxl_base.safetensors"}).status_code == 200
    assert c.get("/api/enhance/face", params={"image": it["id"]}).json()["model"] == "sdxl_base.safetensors"
    assert c.post("/api/enhance", json={"keep_original": True, "image_ids": [shown["ids"][3]], "kind": "textures"}).json()["sent"] == 1
    loaders = [n["inputs"]["ckpt_name"] for n in _queued(1)[0].values() if n["class_type"] == "CheckpointLoaderSimple"]
    ks = next(n["inputs"] for n in _queued(1)[0].values() if n["class_type"] == "KSampler")
    assert loaders == ["sdxl_base.safetensors"] and (ks["sampler_name"], ks["steps"]) == ("dpmpp_2m", 25)  # the setting's model and sampling
    assert c.post("/api/enhance", json={"keep_original": True, "image_ids": [shown["ids"][4]], "kind": "textures", "model": ""}).json()["sent"] == 1
    assert "sdxl_base.safetensors" not in str(_queued(1)[0])  # "": the image's own
    c.put("/api/prefs", json={"key": "enhance.model.model", "value": None})
    # people, with upscaling on top and the sampling set in the window (no other model): the detailer takes the steps and
    # CFG given and keeps the image's own sampler; the image is resized after; it will carry what was done to it as a tag
    r = c.post("/api/enhance", json={"keep_original": True, "image_ids": [shown["ids"][5]], "kind": "people", "upscale": True, "steps": {"upscale": {"scale": 2}},
                                     "sampling": {"steps": 6, "cfg": 1, "sampler_name": None, "scheduler": None}}).json()
    assert r["sent"] == 1, r
    g = _queued(1)[0]
    fd = next(n["inputs"] for n in g.values() if n["class_type"] == "FaceDetailer")
    own = db.connect().execute("SELECT sampler FROM images WHERE id = ?", (shown["ids"][5],)).fetchone()[0]
    assert (fd["steps"], fd["cfg"], fd["sampler_name"]) == (6, 1, own) and "segm_detector_opt" in fd
    assert any(n["class_type"] == "ImageScale" for n in g.values())
    from app import jobvalues
    given = jobvalues.of(db.connect(), r["prompt_ids"][0])
    assert given == {"enhanced": "people-upscaled"}, given  # its own; collection and tags are its prompt's
    # hands: this engine has no detector for them. Asked for alone, that is said; in Everything they are left out
    assert c.post("/api/enhance", json={"keep_original": True, "image_ids": [shown["ids"][6]], "kind": "hands"}).status_code == 400
    every = c.get("/api/enhance/all", params={"image": it["id"]}).json()
    assert [(m["name"], bool(m.get("optional"))) for m in every["missing"] if "hand" in m["name"]] == [("hand_yolov8s.pt", True)]
    assert every["upscale"]["step"] == "upscale" and every["samplers"] and every["sampling"]["steps"] is None
    r = c.post("/api/enhance", json={"keep_original": True, "image_ids": [shown["ids"][6]], "kind": "all"}).json()
    assert r["sent"] == 1 and sum(n["class_type"] == "FaceDetailer" for n in _queued(1)[0].values()) == 2  # face and people
    for _ in range(PATIENT):
        if c.get("/api/comfy/status").json()["ours"] == 0:
            break
        time.sleep(0.05)
    c.post("/api/jobs/watch"); _wait(c)  # what the jobs made, indexed and filed (the app's own watch says nothing)
    made = c.get("/api/images", params={"prompt": [it["prompt_hash"]], "sort": "new"}).json()["items"]
    # the result files under the same prompt, and is described as its original is (made.py): the same seed, steps and
    # sampler, though its job was a light pass with its own. What was done to it is its Enhanced value
    faces = [x for x in made if (x["attrs"].get("enhanced") or {}).get("value") == "face"]
    assert faces, [x["attrs"].get("enhanced") for x in made]
    for x in faces:
        d = c.get(f"/api/images/{x['id']}").json()
        assert (x["seed"], x["steps"], x["cfg"], x["sampler"]) == (it["seed"], it["steps"], it["cfg"], it["sampler"]) and d.get("denoise") != 0.3
        whole = c.get(f"/api/images/{x['id']}/graph").json()
        kinds = [n["class_type"] for n in whole.values()]
        assert "FaceDetailer" in kinds and "EmptyLatentImage" in kinds and kinds.count("KSampler") == 1  # the workflow that makes it in one go


def _idle(c):
    for _ in range(PATIENT):
        if c.get("/api/comfy/status").json()["ours"] == 0:
            break
        time.sleep(0.05)
    c.post("/api/jobs/watch"); _wait(c)  # what the jobs made, indexed and filed


def _auto(c, fc, it):
    """A New task batch of three: the best one (by aesthetic) gets its face enhanced, the others are marked;
    the result isn't judged again; your low stars take back a queued enhancement."""
    from app import auto, context, scores
    con = db.connect()
    for k, v in (("auto.quality.best_n", 1), ("auto.quality.min_stars", 0), ("auto.steps.face", True), ("auto.steps.textures", False), ("auto.steps.upscale", False)):
        prefs.put(k, v)
    # an account's key is kept, used, and never sent back to a page (not even root's): only whether it is set
    r = c.put("/api/prefs", json={"key": "comfy.tokens.civitai", "value": "sekret-key-123"}).json()
    assert r == {"value": "", "set": True} and prefs.get("comfy.tokens.civitai") == "sekret-key-123"
    got = next(p for p in c.get("/api/prefs").json() if p["key"] == "comfy.tokens.civitai")
    assert got["value"] == "" and got["set"] is True and "sekret-key-123" not in c.get("/api/prefs").text
    assert c.put("/api/prefs", json={"key": "comfy.tokens.civitai", "value": None}).json() == {"value": "", "set": False}
    assert c.put("/api/prefs", json={"key": "auto.when.preset", "value": "balanced"}).json()["value"] == "balanced"
    assert prefs.get("auto.quality.best_n") == 3 and [p["value"] for p in c.get("/api/prefs").json() if p["key"] == "auto.when.preset"] == ["balanced"]
    for k, v in (("auto.quality.best_n", 1), ("auto.quality.min_stars", 0), ("auto.steps.textures", False)):
        prefs.put(k, v)
    assert [p["value"] for p in c.get("/api/prefs").json() if p["key"] == "auto.when.preset"] == [""]  # changed: Custom
    _idle(c)  # what the steps before made, in and filed: not counted as this batch's
    prefs.put("auto.when.mode", "on")  # from now on
    r = c.post("/api/gen/submit", json={"image_id": it["id"], "seed_mode": "list", "seed_spec": "901-903"}).json()
    assert r["sent"] == 3
    _idle(c)
    new = con.execute("SELECT id, sha256 FROM images WHERE made_at >= ? ORDER BY id", (float(db.get_setting(con, auto.SINCE)),)).fetchall()
    assert len(new) == 3, [dict(r) for r in con.execute("SELECT id, path, seed, denoise, made_at - ? AS after FROM images WHERE made_at >= ?", (float(db.get_setting(con, auto.SINCE)),) * 2)]
    auto.tick(con, context.comfy_client)
    assert {s for (s,) in con.execute(f"SELECT state FROM auto WHERE image_id IN ({','.join(str(r['id']) for r in new)})")} == {"waiting"}  # no scores yet
    for r, aes in zip(new, (5.0, 6.5, 5.5)):
        con.execute("INSERT INTO scores(sha256, model, aesthetic, match, at) VALUES (?,?,?,?,?)", (r["sha256"], scores.MODEL, aes, 25.0, time.time()))
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM queue").fetchone()[0]
    auto.tick(con, context.comfy_client)
    got = {r["image_id"]: (r["state"], r["reason"]) for r in con.execute("SELECT * FROM auto WHERE image_id IN (?,?,?)", [r["id"] for r in new])}
    assert got[new[1]["id"]][0] == "queued" and got[new[0]["id"]] == got[new[2]["id"]] == ("failed", "not in the best 1 of its batch")
    assert con.execute("SELECT COUNT(*) FROM queue").fetchone()[0] == n + 1 and any(x["class_type"] == "FaceDetailer" for x in _queued(1)[0].values())
    assert c.get(f"/api/images/{new[0]['id']}").json()["auto_reason"] == "not in the best 1 of its batch"
    f = {o["value"]: o["count"] for o in c.get("/api/facets").json()["values"]["auto"]["items"]}
    assert f["failed"] == 2 and f["queued"] == 1
    assert c.get("/api/images", params={"auto": ["failed"]}).json()["total"] == 2
    _idle(c)
    auto.tick(con, context.comfy_client)
    assert con.execute("SELECT COUNT(*) FROM auto WHERE state='skipped' AND reason='already an enhanced image'").fetchone()[0] == 1  # its result
    pv = c.get("/api/auto/preview").json()
    assert pv["of"] > 3 and pv["passed"] + pv["unscored"] + sum(pv["failed"].values()) == pv["of"]
    # enhance anyway, held in the queue; then 1 star (below the minimum) takes it back
    prefs.put("auto.quality.min_stars", 3)
    c.put("/api/queue/paused", json={"paused": True})  # held in ComfyShelf's queue (not handed to the engine)
    try:
        assert c.post("/api/auto/run", json={"image_ids": [new[0]["id"]]}).json()["sent"] == 1
        assert con.execute("SELECT state, reason FROM auto WHERE image_id=?", (new[0]["id"],)).fetchone()[:] == ("queued", "by hand")
        c.post("/api/images/rate", json={"ids": [new[0]["id"]], "stars": 1})
        from app import events
        events.drain()  # what follows a rating reacts to it (listeners/ratings.py)
        assert con.execute("SELECT state, reason FROM auto WHERE image_id=?", (new[0]["id"],)).fetchone()[:] == ("failed", "1 stars, minimum is 3")
        assert not fc.pending
    finally:
        c.put("/api/queue/paused", json={"paused": False})
    prefs.put("auto.when.mode", None)


def test_exact_prompt_inside_a_group_stays_selectable():
    import app.web as web
    with TestClient(web.app) as c:
        hashes = [p["hash"] for p in c.get("/api/prompts").json()]
        c.put("/api/prompts", json={"hashes": hashes, "alias": "grp"})
        f = c.get("/api/facets", params={"prompt": [hashes[0]]}).json()["values"]["prompt"]["items"]
        exact = [o for o in f if o.get("exact")]
        assert len(exact) == 1 and exact[0]["value"] == hashes[0] and exact[0]["alias"] == "grp"
        got = c.get("/api/images", params={"prompt": [hashes[0]], "limit": 1000}).json()["items"]
        assert len([x for x in got if not x.get("making")]) == exact[0]["count"]  # images (one being generated is not counted yet)


def test_prompt_counts_and_focus():
    import app.web as web
    with TestClient(web.app) as c:
        pc = c.get("/api/prompt-nav", params={"meta": "with", "q": "man"}).json()
        assert pc and all(p["count"] >= 1 for p in pc)
        top = pc[0]
        assert c.get("/api/images", params={"meta": "with", "q": "man", "focus": top["hash"]}).json()["total"] == top["count"]
        assert c.get("/api/images", params={"meta": "with", "q": "man", "focus": "#" + top["hash"][:8]}).json()["total"] == top["count"]  # the short form, as copied
        assert c.get("/api/images", params={"meta": "with", "prompt": top["hash"][:8]}).json()["total"] == top["count"]
        by_model = c.get("/api/prompt-nav", params={"meta": "with", "axis": "model"}).json()
        rows = [p["span"] for p in by_model]
        assert rows == sorted(rows, key=lambda r: r < 2) and max(rows) >= 2  # 2+ models first
        # several fields: the number of their combinations, at least as many as either field's
        items = c.get("/api/images", params={"meta": "with", "limit": 500}).json()["items"]
        for p in c.get("/api/prompt-nav", params={"meta": "with", "axis": "model,seed"}).json():
            mine = [x for x in items if x["prompt_hash"] == p["hash"]]
            assert p["span"] == len({(x["model"], x["seed"]) for x in mine})


def test_live_task_over_websocket():
    """Tasks sent from here: node, step x/y and previews come from ComfyUI's websocket."""
    _fresh_queue()
    import app.web as web
    from app import comfy, context
    from app import workers
    from app.monitor import Monitor
    from tests.fake_comfy import FakeComfy
    fc = FakeComfy(TMP / "images" / ".staging", run_seconds=1.6)
    srv, ws = fc.serve(), fc.serve_ws()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    context.comfy_client = comfy.Client(url, client_id="shelf-test")
    context.monitor = Monitor(url, "shelf-test", ws_url=f"ws://127.0.0.1:{ws.socket.getsockname()[1]}/ws")
    workers.register(context.monitor)  # in place of the one the server registered
    try:
        with TestClient(web.app) as c:
            for _ in range(PATIENT):
                if context.monitor.connected:
                    break
                time.sleep(0.05)
            it = c.get("/api/images", params={"meta": "with", "limit": 1, "sort": "old"}).json()["items"][0]  # a plain one, not an enhancement
            assert c.post("/api/gen/submit", json={"image_id": it["id"], "seed_mode": "list", "seed_spec": "777"}).json()["sent"] == 1
            prog = None
            for _ in range(PATIENT):
                s = c.get("/api/comfy/status").json()
                prog = (s.get("live") or {}).get("progress")
                if prog and prog["value"] >= 2:
                    break
                time.sleep(0.05)
            assert s["task"]["running"] and s["task"]["ours"] and s["task"]["seed"] == 777 and s["task"]["model"]
            assert prog["max"] == 8 and prog["node_title"].startswith("KSampler") and prog["sec_per_step"] and prog["left"] is not None
            pv = c.get("/api/comfy/preview")
            assert pv.status_code == 200 and pv.headers["etag"].startswith('"ws-') and pv.headers["content-type"] == "image/png"
            for _ in range(PATIENT):
                s = c.get("/api/comfy/status").json()
                if not s["task"]["running"]:
                    break
                time.sleep(0.05)
            assert s["task"]["seed"] == 777 and not s["live"]["progress"]  # the last task stays on show
            assert c.get("/api/comfy/preview").headers["etag"].startswith('"ws-')  # with its final frame
    finally:
        srv.shutdown(); ws.shutdown(); context.monitor.stop()


class FakeScorer:
    """Stands in for CLIP and the aesthetic predictor: the score is the image's brightness, 3 to 8."""
    def score(self, images, prompts):
        return [(3 + 5 * sum(im.convert("L").getdata()) / (255 * im.width * im.height), 25.0 if p else None, b"\0" * 1536)
                for im, p in zip(images, prompts)]


def _scores(c, ids):
    from app import scores
    con = db.connect()
    while scores.score_batch(con, FakeScorer()):
        pass
    f = c.get("/api/facets").json()
    assert f["scores"]["done"] == f["scores"]["of"] == 29
    # fixed cut points (4.5, 5.2, 5.8, 6.4): the same score always gives the same stars
    sha = con.execute("SELECT sha256 FROM images WHERE id=?", (ids[0],)).fetchone()[0]
    for aes, want in ((4.0, 1), (5.0, 2), (5.5, 3), (6.0, 4), (6.4, 5), (9.0, 5)):
        con.execute("UPDATE scores SET aesthetic=? WHERE sha256=?", (aes, sha)); con.commit()
        d = c.get(f"/api/images/{ids[0]}").json()
        assert (d["auto"], d["stars"], d["aesthetic"], d["match"]) == (want, 0, aes, 25.0)
    # your stars win over predicted ones; "me" and "auto" look at one kind only
    c.post("/api/images/rate", json={"ids": [ids[0]], "stars": 1})
    eff = [x["stars"] or x["auto"] or 0 for x in c.get("/api/images", params={"sort": "stars"}).json()["items"]]
    assert eff == sorted(eff, reverse=True) and len(set(eff)) > 2
    assert c.get("/api/images", params={"stars": ["1"], "starsby": "me"}).json()["total"] == 1
    assert c.get("/api/images", params={"stars": ["0"], "starsby": "me"}).json()["total"] == 28
    assert c.get("/api/images", params={"stars": ["0"], "starsby": "auto"}).json()["total"] == 0  # all scored
    assert c.get("/api/images", params={"stars": ["5"], "starsby": "auto"}).json()["total"] >= 1  # 9.0 above
    assert ids[0] not in [x["id"] for x in c.get("/api/images", params={"stars": ["5"]}).json()["items"]]  # yours: 1
    both = sum(o["count"] for o in c.get("/api/facets").json()["values"]["stars"]["items"])
    assert both == 28 and all(o["value"] for o in c.get("/api/facets", params={"starsby": "auto"}).json()["values"]["stars"]["items"])
    c.post("/api/images/rate", json={"ids": [ids[0]], "stars": 0})
    # the background process: here without the scorer installed, so it says so
    con.execute("DELETE FROM scores WHERE sha256=?", (sha,)); con.commit()
    # the scorer's package made unloadable, installed or not
    stub = TMP / "no_scorer" / "open_clip"
    stub.mkdir(parents=True, exist_ok=True)
    (stub / "__init__.py").write_text("raise ModuleNotFoundError(\"No module named 'open_clip'\")\n")
    was = os.environ.get("PYTHONPATH")
    os.environ["PYTHONPATH"] = str(stub.parent) + (os.pathsep + was if was else "")
    prefs.put("gallery.scores.threads", 1)
    prefs.put("gallery.scores.on", True)  # switching it on starts it
    try:
        for _ in range(PATIENT):
            status = c.get("/api/facets").json()["scores"]["status"]
            if status.startswith("error"):
                break
            time.sleep(0.1)
        assert status.startswith("error: No module named"), status
    finally:
        prefs.put("gallery.scores.on", False)
        os.environ.pop("PYTHONPATH") if was is None else os.environ.update(PYTHONPATH=was)


def _prefs(c, ids):
    from app import context
    keys = {p["key"]: p for p in c.get("/api/prefs").json()}
    assert keys["comfy.server.url"]["group"] == "ComfyUI" and keys["gallery.scores.star_cuts"]["value"] == [4.5, 5.2, 5.8, 6.4]
    for key, bad in (("gallery.scores.star_cuts", "6, 5, 4, 3"), ("gallery.scores.threads", 0), ("comfy.server.url", "localhost"),
                     ("new_task.seeds.range", "1-x"), ("enhance.textures.scale", 3), ("nope", 1), ("enhance.sampling.loras", "x"),
                     ("enhance.sampling.loras", [{"name": "a", "strength": 9}]), ("enhance.sampling.steps", 0)):
        assert c.put("/api/prefs", json={"key": key, "value": bad}).status_code == 400, key
    assert c.put("/api/prefs", json={"key": "library.scan.skip", "value": " a, ,b "}).json()["value"] == ["a", "b"]
    assert c.put("/api/prefs", json={"key": "enhance.sampling.loras", "value": [{"name": " d.safetensors ", "strength": "0.5"}, {"name": ""}]}).json()["value"] \
        == [{"name": "d.safetensors", "strength": 0.5}]
    c.put("/api/prefs", json={"key": "enhance.sampling.loras"})
    c.put("/api/prefs", json={"key": "library.scan.skip"})  # back to the default
    assert prefs.get("library.scan.skip") == []
    before = c.get(f"/api/images/{ids[1]}").json()["auto"]
    c.put("/api/prefs", json={"key": "gallery.scores.star_cuts", "value": "0.1, 0.2, 0.3, 0.4"})  # every scored image: 5 predicted stars
    assert c.get(f"/api/images/{ids[1]}").json()["auto"] == 5 != before
    c.put("/api/prefs", json={"key": "gallery.scores.star_cuts"})
    was = context.comfy_client.url
    c.put("/api/prefs", json={"key": "comfy.server.url", "value": "http://10.0.0.9:8188/"})
    assert context.comfy_client.url == "http://10.0.0.9:8188" and context.monitor.ws_url.startswith("ws://10.0.0.9:8188/ws")
    c.put("/api/prefs", json={"key": "comfy.server.url", "value": was})
    assert c.put("/api/prefs", json={"key": "gallery.scores.threads", "value": 3}).json()["value"] == 3
    c.put("/api/prefs", json={"key": "gallery.scores.threads"})


def _seeds(c):
    from app.query import parse_seeds
    assert parse_seeds(" 2-8, 100,2400-2300 ,") == [(2, 8), (100, 100), (2300, 2400)]
    for bad in ("2-", "a", "1-2-3", "-5"):
        assert c.get("/api/images", params={"seeds": bad}).status_code == 400
    seeds = sorted(x["seed"] for x in c.get("/api/images", params={"limit": 500}).json()["items"] if x["seed"] is not None)
    lo, hi = seeds[0], seeds[len(seeds) // 2]
    n = sum(lo <= s <= hi for s in seeds)
    assert c.get("/api/images", params={"seeds": f"{lo}-{hi}"}).json()["total"] == n
    # typed and picked seeds: any of them
    picked = seeds[-1]
    assert c.get("/api/images", params={"seeds": f"{lo}-{hi}", "seed": [str(picked)]}).json()["total"] == n + seeds.count(picked) * (picked > hi)
    top = c.get("/api/facets").json()["values"]["seed"]
    assert len(top["items"]) <= 6 and top["total"] == len(set(seeds))


def _categories(c):
    from app import naming
    assert naming.clean_alias(" Portrait / red dress ") == "Portrait/red dress" and naming.clean_alias("outdoors/") == "outdoors"
    assert naming.clean_alias("a/b/c") == "a/b-c" and naming.clean_alias("/x") == "x" and naming.clean_alias(" ") is None
    ps = [p for p in c.get("/api/prompts").json() if p["count"]][:2]  # the demo has two prompts
    c.put("/api/prompts", json={"hashes": [ps[0]["hash"]], "alias": "portrait"})  # the category's main name
    c.put("/api/prompts", json={"hashes": [ps[1]["hash"]], "alias": "portrait/two"})
    items = c.get("/api/facets", params={"prompt": ["alias:portrait/two"]}).json()["values"]["prompt"]["items"]
    cat = next(o for o in items if o["value"] == "cat:portrait")
    assert [ch["value"] for ch in cat["children"]] == ["alias:portrait", "alias:portrait/two"]  # one category, main name first
    assert "alias:portrait" not in [o["value"] for o in items]
    assert cat["count"] == ps[0]["count"] + ps[1]["count"] and cat["members"] == 2
    assert c.get("/api/images", params={"prompt": ["cat:portrait"]}).json()["total"] == cat["count"]
    assert c.get("/api/images", params={"prompt": ["alias:portrait"]}).json()["total"] == ps[0]["count"]
    found = c.get("/api/facets/prompt", params={"q": "two"}).json()
    found = found["items"] if isinstance(found, dict) else found
    assert [ch["alias"] for o in found if o.get("category") for ch in o["children"]] == ["portrait/two"]  # in its category
    # renaming the category renames every alias in it, its main name too
    assert c.put("/api/prompt-categories", json={"old": "portrait", "new": "people"}).json() == {"aliases": 2, "category": "people"}
    assert sorted(p["alias"] for p in c.get("/api/prompts").json() if p["alias"] and p["alias"].startswith("people")) == ["people", "people/two"]
    # the folders: the category's, with its names inside
    pa = {ps[0]["hash"]: "people", ps[1]["hash"]: "people/two"}
    assert [naming.prompt_folder({"prompt_hash": p["hash"]}, pa) for p in ps] == ["people", "people/two"]
    # a category of just its main name is a plain alias
    c.put("/api/prompts", json={"hashes": [ps[1]["hash"]], "alias": "other"})
    vals = [o["value"] for o in c.get("/api/facets").json()["values"]["prompt"]["items"]]
    assert "alias:people" in vals and "cat:people" not in vals
    c.put("/api/prompts", json={"hashes": [p["hash"] for p in ps], "alias": "group"})  # as the tests after this expect


def test_workers_start_and_stop():
    """Every background worker runs with the server, reports itself, and stops with it."""
    import app.web as web
    from app import workers
    with TestClient(web.app) as c:
        st = {w["name"]: w for w in c.get("/api/workers").json()}
        assert {"monitor", "auto-scan", "scores", "auto-enhance"} <= set(st)
        assert all(w["alive"] for n, w in st.items() if n != "scores")  # scores: off in tests
    assert not any(w["alive"] for w in workers.status())


def test_process_worker_restarts_and_stops(tmp_path):
    """A worker process that ends on its own is started again; stopping it ends it."""
    from app.workers import Process
    p = Process("t", "http.server", lambda: ["0", "--bind", "127.0.0.1", "--directory", str(tmp_path)], pause=0.2)
    p.start()
    for _ in range(PATIENT):
        if p.status()["alive"]:
            break
        time.sleep(0.1)
    first = p.status()["pid"]
    p._proc.kill()
    for _ in range(PATIENT):
        s = p.status()
        if s["alive"] and s["pid"] != first:
            break
        time.sleep(0.1)
    assert s["restarts"] == 1 and s["alive"]
    p.stop()
    assert not p.status()["alive"]


def test_every_route_answers_as_declared():
    """Each JSON route, called as the page calls it: with COMFYSHELF_STRICT_API (tests/conftest.py) a response
    that isn't what its route declares fails here, so the generated frontend types stay true."""
    _fresh_queue()
    import json as _json
    import app.web as web
    from app import comfy, context, shelf
    from tests.fake_comfy import FakeComfy
    from tests.test_queue import graph
    fc = FakeComfy(TMP / "images" / ".staging", run_seconds=0.05)
    fc.paused = True
    srv = fc.serve()
    context.comfy_client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    wf = TMP / "comfyui" / "user" / "default" / "workflows"
    context.shelf = shelf.Shelf(wf / "shelf")
    wf.mkdir(parents=True, exist_ok=True)
    (wf / "mine.json").write_text(_json.dumps(graph(5)))
    try:
        with TestClient(web.app) as c:
            def ok(r):
                assert r.status_code < 300, (r.request.method, str(r.request.url), r.status_code, r.text[:300])
                return r.json()
            from app import jobqueue
            jobqueue.set_paused(db.connect(), True)
            pids = [jobqueue.add(db.connect(), graph(s)) for s in (1, 2, 3)]
            q = ok(c.get("/api/queue"))
            assert [j["id"] for j in q["pending"]] == pids
            assert ok(c.post("/api/queue/move", json={"ids": [pids[2]], "to": "top"}))["moved"] == 1
            ok(label(c, jobs=[pids[0]], collection="contract"))
            ok(label(c, jobs=[pids[1]], collection="night", tags=["dark"]))  # a job: its prompt's, recorded now
            # the Attributes window on jobs: a value set on the prompt goes to the jobs' prompts (no override from the queue)
            from app import labels as labels_mod
            ok(c.put("/api/attributes/collection/values", json={"jobs": [pids[2]], "value": "outdoors/market"}))
            ok(c.put("/api/attributes/tags/values", json={"jobs": [pids[2]], "value": ["busy", "sunny"]}))
            # the jobs' images, cards like any image's: they have their prompt's values, and are given values the same way
            from app import placeholders
            placeholders.sync(db.connect())
            theirs = ok(c.post("/api/queue/images", json={"ids": pids + [f"gone-{i:04}-{'x' * 30}" for i in range(50)]}))["items"]
            assert len(theirs) == 3 and all(x["making"] in pids and x["collection"] == "outdoors/market" and x["tags"] == ["busy", "sunny"] for x in theirs)
            ok(c.put("/api/attributes/collection/values", json={"images": [theirs[0]["id"]], "value": "outdoors/stalls"}))  # not generated yet: its prompt's, never an override
            again = ok(c.post("/api/queue/images", json={"ids": pids}))["items"]
            assert all(x["collection"] == "outdoors/stalls" and not x["own_collection"] for x in again)
            ok(c.put("/api/attributes/collection/values", json={"jobs": [pids[0]], "value": "outdoors/market"}))
            assert next(j for j in ok(c.get("/api/queue"))["pending"] if j["id"] == pids[2])["prompt_alias"] == "outdoors/market"
            h = comfymeta_hash(graph(3))
            assert labels_mod.prompt_collection(db.connect(), 0, h) == "outdoors/market"
            from app import jobvalues
            assert jobvalues.of(db.connect(), pids[2]) == {}  # nothing of its own: they are its prompt's
            assert ok(c.post("/api/attributes/prompts/values", json={"ids": [h]}))["attrs"]["collection"] == {"value": "outdoors/market", "mixed": False}
            assert ok(c.get(f"/api/queue/{pids[0]}/workflow/x.json"))
            ok(c.get(f"/api/comfy/task/{pids[0]}"))
            ok(c.get("/api/comfy/status"))
            ok(c.get("/api/comfy/options"))
            assert ok(c.post("/api/queue/cancel", json={"ids": [pids[1]]}))["cancelled"] == 1
            fc.paused = False
            for _ in range(PATIENT):
                if not fc.pending and not fc.running:
                    break
                time.sleep(0.05)
            ok(c.get("/api/queue"))  # with finished jobs
            ok(c.get("/api/models"))
            o = ok(c.get("/api/workflows"))
            ok(c.get("/api/workflows/files"))
            fam = next(f for f in o["families"] if f.get("workflows"))
            ok(c.put("/api/workflows/shelve", json={"path": "mine.json", "family": fam["family"]}))
            w = next(x for x in context.shelf.workflows(fam["family"]) if x["graph"])
            node, key = next((k, i) for k, n in w["graph"].items() for i in ("ckpt_name", "unet_name") if i in n.get("inputs", {}))
            ok(c.put("/api/workflows/file", json={"family": fam["family"], "name": w["name"], "node": node, "key": key, "use": "x.safetensors"}))
            ok(c.put("/api/workflows/lora", json={"wanted": "dmd2", "use": "dmd2.safetensors"}))
            ok(c.put("/api/models/family", json={"file": "x.safetensors", "family": "sdxl"}))
            ok(c.get("/api/aliases"))
            ok(c.put("/api/aliases", json={"kind": "model", "name": "x", "alias": "ex"}))
            h = ok(c.get("/api/prompts"))[0]["hash"]
            ok(c.put(f"/api/prompts/{h}", json={"alias": "solo"}))
            ok(c.post("/api/comfy/interrupt", json={"prompt_id": "none"}))
            for path in ("/api/attributes", "/api/facets", "/api/facets/model", "/api/images", "/api/images/ids", "/api/prompt-nav", "/api/prefs",
                         "/api/jobs", "/api/workers", "/api/auto/preview"):
                ok(c.get(path))
    finally:
        srv.shutdown()


def test_canvas_opens_saves_and_runs_a_workflow():
    """An image's workflow on the canvas: opened (its job laid out), saved to and read from the engine, run;
    the job's nodes report as they finish, and the image it makes carries the canvas."""
    _fresh_queue()
    import app.web as web
    from app import comfy, context, jobs as jobs_mod, workers
    from app.monitor import Monitor
    from tests.fake_comfy import FakeComfy
    if not any((TMP / "images").rglob("*.png")):  # run alone
        make_demo(TMP / "images")
    for k, v in (("library.scan.min_age", 0), ("library.scan.every_minutes", 0), ("gallery.scores.on", False)):
        prefs.put(k, v)
    fc = FakeComfy(TMP / "images" / ".staging", run_seconds=0.2)
    srv, ws = fc.serve(), fc.serve_ws()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    context.comfy_client = comfy.Client(url, client_id="canvas-test")
    context.monitor = Monitor(url, "canvas-test", ws_url=f"ws://127.0.0.1:{ws.socket.getsockname()[1]}/ws")
    workers.register(context.monitor)
    try:
        with TestClient(web.app) as c:
            for _ in range(PATIENT):
                if context.monitor.connected:
                    break
                time.sleep(0.1)
            jobs_mod.run_now("scan", context.settings)
            img = next(i for i in c.get("/api/images", params={"limit": 50}).json()["items"] if i["has_meta"])
            r = c.get(f"/api/canvas/image/{img['id']}")
            assert r.status_code == 200, r.json()
            assert r.json()["nodes"] and r.json()["links"]
            # Inpaint: the image on a Load Image node (uploaded to the engine), the masked part drawn again with the
            # image's own model and prompt, the rest kept as it was
            wf = c.get(f"/api/canvas/inpaint/{img['id']}").json()
            kinds = [n["type"] for n in wf["nodes"]]
            for k in ("LoadImage", "SetLatentNoiseMask", "KSampler", "ImageCompositeMasked", "SaveImage", "CLIPTextEncode"):
                assert k in kinds, (k, kinds)
            assert "EmptyLatentImage" not in kinds
            load = next(n for n in wf["nodes"] if n.get("title") == "Image to inpaint")
            assert load["widgets_values"][0] in fc.uploads
            assert c.get("/api/canvas/inpaint/999999").status_code == 404
            # a template applied to a video (its Enhance menu): on the canvas with the video in its loader, or queued
            from tests.samples import write_mp4
            video = write_mp4(TMP / "images" / "apply-test.mp4", None, frames=6)
            jobs_mod.run_now("scan", context.settings)
            vid = next(i for i in c.get("/api/images", params={"limit": 500, "kind": "videos"}).json()["items"] if i["path"].endswith("apply-test.mp4"))
            try:
                slower = "local:shelf/Video/slower_video.json"
                wf = c.get(f"/api/apply/{vid['id']}", params={"path": slower}).json()
                load = next(n for n in wf["nodes"] if n["type"] == "LoadVideo")
                assert load["widgets_values"][0] in fc.uploads and wf["definitions"]["subgraphs"]
                assert c.get(f"/api/apply/{img['id']}", params={"path": slower}).status_code == 422  # a picture: not for it
                assert c.get(f"/api/apply/{vid['id']}", params={"path": "local:shelf/Basics/simple_image.json"}).status_code == 422
                r = c.post("/api/apply", json={"path": slower, "image_ids": [vid["id"]]})  # the engine lacks its model
                assert (r.json()["sent"], r.json()["failed"]) == (0, 1) and "film_net_fp16" in r.json()["reasons"][0]
                before = set(fc.uploads)
                r = ask(c, "/api/apply", {"path": "local:shelf/Upscale/upscale_video.json", "image_ids": [vid["id"], img["id"]]})
                assert (r["sent"], r["skipped"], r["failed"]) == (1, 1, 0), r
                # queueing asks the engine nothing: the video goes with its job, handed in when the job runs
                from app import db as db_mod
                got = db_mod.connect().execute("SELECT inputs FROM queue ORDER BY created_at DESC LIMIT 1").fetchone()["inputs"]
                assert "apply-test.mp4" in got and set(fc.uploads) == before
                # Fix identity: the first frame to click the person on; queued only once they are clicked
                ff = c.get(f"/api/apply/{vid['id']}/first-frame")
                assert ff.status_code == 200 and ff.headers["content-type"] == "image/webp"
                r = c.post("/api/apply", json={"path": "local:shelf/Video/wan22_fix_identity.json", "image_ids": [vid["id"]]})
                assert r.status_code == 422 and r.json()["detail"] == "Click where the person is on the first frame."
                # Extend twice from the same video: two tries, neither a repeat of the other (a new seed each). The queue
                # held meanwhile: the jobs counted below are all still in it, however slow the machine
                c.put("/api/queue/paused", json={"paused": True})
                from unittest import mock
                with mock.patch("app.routes.applying.graph_mod.check", lambda job, defs: []):  # an engine with Wan 2.2
                    extend = "local:shelf/Video/wan22_extend_video.json"
                    for prompt in ("nil", "nil", "a fox"):
                        assert c.post("/api/apply", json={"path": extend, "image_ids": [vid["id"]], "values": {"Prompt": prompt}}).status_code == 200
                q = c.get("/api/queue").json()
                tries = [j for j in q["running"] + q["pending"] if j.get("positive") in ("nil", "a fox")]  # one may have started
                assert len(tries) == 3 and not any(j["dup_of"] for j in tries), [(j["positive"], j["dup_of"]) for j in tries]
                with mock.patch("app.routes.applying.graph_mod.check", lambda job, defs: []):  # three takes at once
                    r = c.post("/api/apply", json={"path": extend, "image_ids": [vid["id"]], "values": {"Prompt": "a cat"}, "seeds": {"mode": "random", "count": 3}}).json()
                    listed = c.post("/api/apply", json={"path": extend, "image_ids": [vid["id"]], "values": {"Prompt": "a dog"}, "seeds": {"mode": "list", "spec": "5-6"}}).json()
                    assert listed["sent"] == 2
                    assert c.post("/api/apply", json={"path": extend, "image_ids": [vid["id"]], "seeds": {"mode": "list", "spec": "x"}}).status_code == 422
                # its details say what was chosen for a video, and what was done to one since (Slower)
                import random
                from app import canvas as canvas_mod
                from tests.test_templates import DEFS
                job_of = lambda name: canvas_mod.to_api(json.loads(Path(f"templates/Video/{name}.json").read_text()), DEFS, random.Random(0))  # noqa: E731
                h3 = write_mp4(TMP / "images" / "facts-h3.mp4", job_of("h3_image_to_video"), frames=6)
                jobs_mod.run_now("scan", context.settings)
                one = next(i for i in c.get("/api/images", params={"limit": 500, "kind": "videos"}).json()["items"] if i["path"].endswith("facts-h3.mp4"))
                rows = {(f["group"], f["label"]): f["value"] for f in c.get(f"/api/images/{one['id']}").json()["facts"]}
                assert rows[("model", "kind")] == "Image to video" and rows[("video", "sound")] == "made with the video" and rows[("video", "made")] == "in one go"
                assert rows[("settings", "megapixels")] == "0.4"
                h3.unlink()
                jobs_mod.run_now("scan", context.settings)
                # several pictures picked: one job of them all, for each seed, which keeps them in the gallery
                pics = [i["id"] for i in c.get("/api/images", params={"limit": 50, "kind": "images"}).json()["items"]][:3]
                with mock.patch("app.routes.applying.graph_mod.check", lambda job, defs: []):  # an engine with H3
                    scene = {"path": "local:shelf/Video/h3_reference_to_video.json", "values": {"Prompt": "the man in picture 3"}}
                    first = next(x for x in c.get(f"/api/apply/{pics[2]}/settings", params={"path": scene["path"]}).json()["settings"] if x["name"] == "Prompt")
                    assert first["value"] == "" and "picture 1" in first["placeholder"]  # a new scene: no picture's own prompt
                    assert c.post("/api/apply", json={**scene, "image_ids": [pics[2], pics[0], pics[1]]}).json()["sent"] == 1
                    assert c.post("/api/apply", json={**scene, "image_ids": pics[:1]}).status_code == 422
                    onto = c.get(f"/api/apply/{pics[2]}", params={"path": scene["path"], "others": f"{pics[0]},{pics[1]}"}).json()
                    assert "nodes" in onto, onto
                    assert len({n["widgets_values"][0] for n in onto["nodes"] if n["type"] == "LoadImage"}) == 3
                job = next(j for j in c.get("/api/queue").json()["pending"] if j.get("positive") == "the man in <Picture 3>")
                con = db_mod.connect()
                files = [Path(con.execute("SELECT path FROM images WHERE id = ?", (i,)).fetchone()["path"]).name for i in (pics[2], pics[0], pics[1])]
                given = con.execute("SELECT inputs FROM queue WHERE id = ?", (job["id"],)).fetchone()["inputs"]
                assert sorted(files, key=given.index) == files  # each picture goes with it, in the order asked
                assert con.execute("SELECT kind FROM submissions WHERE prompt_id = ?", (job["id"],)).fetchone()["kind"] == "task"
                assert len(c.get(f"/api/queue/{job['id']}/artifacts").json()) == 3  # what it is made from, all three
                c.post("/api/queue/cancel", json={"ids": [job["id"]]})
                # the prompt left as the window showed it (the video's latest): the job has that, never the template's sample
                from tests import samples as smp
                said = write_mp4(TMP / "images" / "apply-said.mp4", smp.graph(ckpt="juggernautXL_ragnarok.safetensors", loras=()), frames=6)
                jobs_mod.run_now("scan", context.settings)
                vs = next(i for i in c.get("/api/images", params={"limit": 500, "kind": "videos"}).json()["items"] if i["path"].endswith("apply-said.mp4"))
                shown = next(x["value"] for x in c.get(f"/api/apply/{vs['id']}/settings", params={"path": extend}).json()["settings"] if x["name"] == "Prompt")
                assert shown and "turns toward the window" not in shown
                with mock.patch("app.routes.applying.graph_mod.check", lambda job, defs: []):
                    assert c.post("/api/apply", json={"path": extend, "image_ids": [vs["id"]]}).json()["sent"] == 1
                mine = [j["id"] for j in c.get("/api/queue").json()["pending"] if j.get("positive") == shown]
                assert mine
                c.post("/api/queue/cancel", json={"ids": mine})
                said.unlink(missing_ok=True)
                jobs_mod.run_now("scan", context.settings)
                takes = [j for j in c.get("/api/queue").json()["pending"] if j.get("positive") == "a cat"]
                assert r["sent"] == 3 and len(takes) == 3 and not any(j["dup_of"] for j in takes)  # each its own seed
                subs = {(k, s_) for k, s_ in db.connect().execute("SELECT kind, source_id FROM submissions WHERE source_id = ?", (vid["id"],))}
                assert subs == {("apply", vid["id"]), ("extend", vid["id"])}  # each job knows the video it started from
                # what a template makes goes where its source is: the video's collection and tags, with a prompt or without
                from tests.samples import label
                from app.attributes import creation
                assert label(c, images=[vid["id"]], collection="inherit/video", tags=["blue"]).status_code < 300
                with mock.patch("app.routes.applying.graph_mod.check", lambda job, defs: []):
                    c.post("/api/apply", json={"path": extend, "image_ids": [vid["id"]], "values": {"Prompt": "a heron"}})
                c.post("/api/apply", json={"path": "local:shelf/Upscale/upscale_video.json", "image_ids": [vid["id"]]})
                cc = db.connect()
                for j in cc.execute("SELECT q.id FROM queue q JOIN submissions s ON s.prompt_id = q.id WHERE s.source_id = ? ORDER BY s.created DESC LIMIT 2", (vid["id"],)):
                    space = cc.execute("SELECT profile FROM queue WHERE id = ?", (j[0],)).fetchone()[0]
                    assert creation.of_job(cc, j[0], space) == {"collection": "inherit/video", "tags": ["blue"]}, (j[0], creation.of_job(cc, j[0], space))
                # who a click picks: a job at the front that keeps nothing and has no card in the gallery
                assert c.post(f"/api/apply/{vid['id']}/picked", json={"points": "[]"}).status_code == 422
                pk = c.post(f"/api/apply/{vid['id']}/picked", json={"points": '[{"x": 4, "y": 4}]'})
                assert pk.status_code == 200, pk.text
                row = db.connect().execute("SELECT source, graph FROM queue WHERE id = ?", (pk.json()["prompt_id"],)).fetchone()
                assert row["source"] == "Preview" and '"positive_coords": "[{\\"x\\": 4' in row["graph"]
                assert not any(i["path"] == f"job:{pk.json()['prompt_id']}" for i in c.get("/api/images", params={"limit": 500, "kind": "videos"}).json()["items"])
                c.post("/api/queue/cancel", json={"ids": [pk.json()["prompt_id"]]})
            finally:
                q = c.get("/api/queue").json()  # what these checks queued: cancelled, so the runs below do not wait behind it
                c.post("/api/queue/cancel", json={"ids": [j["id"] for j in q["running"] + q["pending"] if j.get("id") != "other"]})
                c.put("/api/queue/paused", json={"paused": False})
                video.unlink(missing_ok=True)
                jobs_mod.run_now("scan", context.settings)
            from tests import samples
            r = c.post("/api/canvas/open", json={"data": samples.graph(ckpt="juggernautXL_ragnarok.safetensors", loras=())})
            wf = r.json()  # a job (the API format) laid out, as a workflow file
            assert len(wf["nodes"]) == 15 and wf["links"]
            nodes = c.get("/api/canvas/nodes").json()
            assert {"name": "control_after_generate", "input": None, "prompt": False, "control_of": "seed",
                    "default": "randomize", "page": None, "own": False} in nodes["widgets"]["KSampler"]
            # a workflow's own node types alone: what the canvas shows it with before the whole list is in
            few = c.post("/api/canvas/nodes/of", json={"types": ["KSampler", "KSampler", "NoSuchNode"]}).json()
            assert list(few["nodes"]) == ["KSampler"] and few["nodes"]["KSampler"] == nodes["nodes"]["KSampler"]
            assert few["widgets"] == {"KSampler": nodes["widgets"]["KSampler"]}
            assert c.put("/api/canvas/workflow", json={"path": "tests/mine", "workflow": wf}).json() == {"ok": True}
            assert c.get("/api/canvas/workflows").json() == ["tests/mine.json"]
            assert c.post("/api/canvas/workflow/move", json={"path": "tests/mine.json", "to": "tests/renamed"}).json() == {"ok": True}
            assert c.get("/api/canvas/workflows").json() == ["tests/renamed.json"]
            c.put("/api/canvas/workflow", json={"path": "tests/other", "workflow": wf})
            assert c.post("/api/canvas/workflow/move", json={"path": "tests/renamed", "to": "tests/other"}).status_code == 409   # never over another
            assert c.delete("/api/canvas/workflow", params={"path": "tests/other"}).json() == {"ok": True}
            assert c.post("/api/canvas/workflow/move", json={"path": "tests/renamed", "to": "tests/mine"}).json() == {"ok": True}
            assert c.get("/api/canvas/workflow", params={"path": "tests/mine.json"}).json() == wf
            r = c.post("/api/canvas/run", json={"workflow": wf})
            assert r.status_code == 200, r.json()
            pid = r.json()["prompt_id"]
            for _ in range(PATIENT):
                st = c.get(f"/api/canvas/run/{pid}").json()
                if st["finished"]:
                    break
                time.sleep(0.05)
            assert st["finished"] and not st["error"], (st, context.monitor.connected, context.monitor.error)
            out = next(iter(st["outputs"].values()))["images"][0]
            v = c.get("/api/canvas/view", params={"filename": out["filename"], "subfolder": out.get("subfolder", ""), "type": "output"})  # as the page asks: where the history says
            assert v.status_code == 200 and v.content[:4] == b"\x89PNG"
            jobs_mod.run_now("watch", context.settings)  # as the app does every second: the staging folder
            time.sleep(1.1); jobs_mod.run_now("watch", context.settings)  # old enough: filed away from the staging folder
            view = {"filename": out["filename"], "subfolder": out.get("subfolder", ""), "type": "output"}
            assert not (context.settings.staging_dir / view["subfolder"] / view["filename"]).exists()
            assert c.get("/api/canvas/view", params=view).content == v.content  # the node still shows it, from where it went
            made = c.get("/api/images", params={"limit": 1}).json()["items"][0]
            back = c.get(f"/api/canvas/image/{made['id']}").json()
            save = next(n for n in back["nodes"] if n["type"] == "SaveImage")
            # its canvas, as it was, the output node saying how the image is filed now (here: its prompt's collection, if any)
            shown = save["properties"].pop("comfyshelf", {})
            assert back == wf and shown.get("collection", "") == ("" if made["collection"] == "default" else made["collection"])
            # an output node: no prefix of the creator's (ComfyShelf files things), a collection and tags instead, both optional
            assert next(n for n in wf["nodes"] if n["type"] == "SaveImage")["widgets_values"] == ["ComfyShelf"]
            sent = json.loads(db.connect().execute("SELECT graph FROM queue WHERE id = ?", (pid,)).fetchone()[0])
            assert sent[str(save["id"])]["inputs"]["filename_prefix"] == f":root:/cs-{save['id']}~{pid[:8]}"  # named by its node and its job
            mine = json.loads(json.dumps(wf))
            for n in mine["nodes"]:
                if n["type"] == "SaveImage":
                    n["properties"]["comfyshelf"] = {"collection": "canvas/tests", "tags": ["made here", "canvas"]}
                if n["type"] == "KSampler":
                    n["widgets_values"][0] = 424242
            pid2 = c.post("/api/canvas/run", json={"workflow": mine}).json()["prompt_id"]
            from app import placeholders
            placeholders.sync(db.connect())  # as the queue's tick does: the image it will be, in the gallery
            for _ in range(PATIENT):
                if c.get(f"/api/canvas/run/{pid2}").json()["finished"]:
                    break
                time.sleep(0.05)
            soon_id = c.get(f"/api/comfy/task/{pid2}").json()["image_id"]  # its image, a row of the gallery before it is generated
            rated = c.post("/api/images/rate", json={"ids": [soon_id], "stars": 4})
            assert rated.json().get("rated") == 1, (soon_id, rated.status_code, rated.json(), c.get(f"/api/comfy/task/{pid2}").json())  # rated like any image
            # its image, before it arrives: in the gallery where it will be (the newest first), with what it will have
            for _ in range(100):  # the queue's worker settles the job: done
                if db.connect().execute("SELECT state FROM queue WHERE id = ?", (pid2,)).fetchone()[0] == "done":
                    break
                time.sleep(0.05)
            soon = c.get("/api/images", params={"limit": 5}).json()  # being generated: shown always
            assert soon["items"][0]["id"] == soon_id
            # being generated, else just arrived (the scanner can be quicker than this test): the same row either way
            assert soon["items"][0]["making"] in (pid2, None), soon["items"][0]
            assert soon["items"][0]["stars"] == 4 and soon["items"][0]["collection"] == "canvas/tests" and soon["items"][0]["seed"] == 424242
            assert c.get("/api/images", params={"limit": 5, "coll": "elsewhere"}).json()["total"] == 0  # not in these filters
            # in the queue the job has its collection at once: its prompt's
            assert next(j for j in c.get("/api/queue").json()["finished"] if j["id"] == pid2)["prompt_alias"] == "canvas/tests"
            from app import canvas as canvas_mod
            fresh = json.loads(json.dumps(mine))  # a prompt not seen before: the collection and tags are the prompt's, from the moment it is queued
            for n in fresh["nodes"]:
                if n["type"] == "SaveImage":
                    n["properties"]["comfyshelf"] = {"collection": "canvas/new", "tags": ["fresh"]}
            job = canvas_mod.to_api(fresh, lambda t: c.get("/api/canvas/nodes").json()["nodes"].get(t))
            texts = [k for k, n in job.items() if isinstance(n["inputs"].get("text"), str) or isinstance(n["inputs"].get("text_g"), str)]
            assert texts
            from app import comfymeta, labels as labels_mod, users as users_mod
            for k in texts:
                for key in ("text", "text_g", "text_l", "string_a"):
                    if isinstance(job[k]["inputs"].get(key), str):
                        job[k]["inputs"][key] = "a prompt nobody has seen, " + job[k]["inputs"][key]
            for n in job.values():
                if isinstance(n["inputs"].get("string_a"), str):
                    n["inputs"]["string_a"] = "a prompt nobody has seen, " + n["inputs"]["string_a"]
            h = comfymeta.parse_graph(job)["prompt_hash"]
            from app.attributes import creation
            creation.queued(db.connect(), "no-job", job, {"collection": "canvas/new", "tags": ["fresh"]}, users_mod.ROOT_PROFILE)
            from app.attributes import storage
            assert labels_mod.prompt_collection(db.connect(), users_mod.ROOT_PROFILE, h) == "canvas/new"
            assert storage.prompt_values(db.connect(), "tags", users_mod.ROOT_PROFILE, h) == ["fresh"]
            creation.queued(db.connect(), "no-job", job, {"collection": "elsewhere", "tags": None}, users_mod.ROOT_PROFILE)  # chosen again: the prompt's
            assert labels_mod.prompt_collection(db.connect(), users_mod.ROOT_PROFILE, h) == "elsewhere"
            db.connect().execute("DELETE FROM prompts WHERE hash = ?", (h,))
            db.connect().execute("DELETE FROM attribute_values WHERE kind = 'prompt' AND target = ?", (h,)); db.connect().commit()
            jobs_mod.run_now("watch", context.settings)
            made2 = c.get("/api/images", params={"limit": 1}).json()["items"][0]
            assert made2["id"] == soon["items"][0]["id"] and not made2.get("making")  # the queued image became it: the same card
            assert made2["seed"] == 424242 and made2["collection"] == "canvas/tests" and sorted(made2["tags"]) == ["canvas", "made here"], made2
            assert made2["stars"] == 4 and c.get(f"/api/comfy/task/{pid2}").json()["image_id"] == made2["id"]  # the side panel follows it there
            assert all(x.get("making") != pid2 for x in c.get("/api/images").json()["items"])  # here: itself
            assert made2["id"] == soon_id  # the same row all along
            c.post("/api/images/rate", json={"ids": [made2["id"]], "stars": 5})
            assert c.get(f"/api/images/{made2['id']}").json()["stars"] == 5
            c.post("/api/images/rate", json={"ids": [made2["id"]], "stars": 0})
            again = c.get(f"/api/canvas/image/{made2['id']}").json()  # opened from the image: filled in from it
            assert next(n for n in again["nodes"] if n["type"] == "SaveImage")["properties"]["comfyshelf"] == {"collection": "canvas/tests", "tags": ["made here", "canvas"]}
            label(c, images=[made2["id"]], collection="moved")  # and from how it is filed now
            again = c.get(f"/api/canvas/image/{made2['id']}").json()
            assert next(n for n in again["nodes"] if n["type"] == "SaveImage")["properties"]["comfyshelf"]["collection"] == "moved"
            label(c, images=[made2["id"]], inherit=["collection", "tags"])  # as it was, for the tests after
            # a job laid out (an image without its canvas, a queued task): the filing ComfyShelf put in it is not shown
            laid = c.post("/api/canvas/open", json={"data": sent}).json()
            assert next(n for n in laid["nodes"] if n["type"] == "SaveImage")["widgets_values"] == ["ComfyShelf"]
            # a batch sent to the front stays in its order: each job right behind the one before it
            fc.paused = True
            held = [c.post("/api/canvas/run", json={"workflow": wf}).json()["prompt_id"] for _ in range(2)]  # the first may start; the second waits
            batch, last = [], None
            for _ in range(3):
                last = c.post("/api/canvas/run", json={"workflow": wf, "front": True, "after": last}).json()["prompt_id"]
                batch.append(last)
            order = [r["id"] for r in db.connect().execute("SELECT id FROM queue WHERE state = 'waiting' ORDER BY position")]
            assert [i for i in order if i in batch] == batch and order.index(batch[-1]) < order.index(held[-1]), (order, batch, held)
            c.post("/api/queue/cancel", json={"ids": [*held, *batch]})
            fc.paused = False
            # a node wired to nothing (a spare prompt): no error; the job runs without it, and says so
            spare = json.loads(json.dumps(wf))
            enc = next(n for n in spare["nodes"] if n["type"].startswith("CLIPTextEncode"))
            spare["nodes"].append({**json.loads(json.dumps(enc)), "id": 900, "title": "Spare prompt", "inputs": [{**i, "link": None} for i in enc["inputs"]],
                                   "outputs": [{**o, "links": []} for o in enc["outputs"]]})
            r = c.post("/api/canvas/run", json={"workflow": spare})
            assert r.status_code == 200 and r.json()["unused"] == ["Spare prompt"], r.json()
            assert "900" not in json.loads(db.connect().execute("SELECT graph FROM queue WHERE id = ?", (r.json()["prompt_id"],)).fetchone()[0])
            c.post("/api/queue/cancel", json={"ids": [r.json()["prompt_id"]]})
            bad = json.loads(json.dumps(wf))
            bad["nodes"][0]["type"] = "NoSuchNode"
            r = c.post("/api/canvas/run", json={"workflow": bad})
            assert r.status_code == 422 and "The node NoSuchNode is not installed" in r.json()["detail"]
            png = v.content  # an image for a LoadImage node: into the engine's input folder, never over another
            names = [c.post("/api/canvas/upload", params={"name": "../in.png"}, content=png, headers={"content-type": "image/png"}).json()["name"]
                     for _ in range(2)]
            assert names == ["in.png", "in (1).png"] and fc.uploads["in.png"] == png
            assert c.get("/api/canvas/view", params={"filename": "in.png", "type": "input"}).content == png
            t = c.get("/api/canvas/templates").json()  # ComfyUI's templates, through the engine
            assert t["core"][0]["templates"][0]["name"] == "default" and t["packs"] == {"some-pack": ["example"]}
            assert c.get("/api/canvas/template", params={"path": "default.json"}).json()["nodes"][0]["type"] == "EmptyLatentImage"
            assert c.get("/api/canvas/template", params={"path": "../x"}).status_code == 400
    finally:
        srv.shutdown(); ws.shutdown(); context.monitor.stop()


def test_manager_routes_and_applying_through_the_builder(monkeypatch):
    """The Manager's routes: the engine's state (as set, as built, as running), packs added and removed, and
    Apply asking the builder (a stand-in here) to rebuild."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import app.web as web
    from app import comfy, context
    from tests.fake_comfy import FakeComfy
    cfg = TMP / "engine"
    (cfg / "built").mkdir(parents=True, exist_ok=True)
    sha = "c" * 40
    for d in (cfg, cfg / "built"):
        (d / "comfyui.txt").write_text("v0.47.2\n")
        (d / "packs.txt").write_text(f"# FaceDetailer\nhttps://github.com/ltdrdata/ComfyUI-Impact-Pack {sha}\n")
    monkeypatch.setenv("ENGINE_CONFIG", str(cfg))
    builds = []

    class Builder(BaseHTTPRequestHandler):
        def do_POST(self):
            builds.append(self.path)
            self.send_response(202 if len(builds) == 1 else 409)
            self.end_headers()
            self.wfile.write(b'{"started": true}' if len(builds) == 1 else b'{"error": "a build is running"}')

        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"running": True, "ok": None, "started": 1.0, "finished": None, "step": "building", "log": ["#1 ..."]}).encode())

        def log_message(self, *a):
            pass

    b = ThreadingHTTPServer(("127.0.0.1", 0), Builder)
    threading.Thread(target=b.serve_forever, daemon=True).start()
    monkeypatch.setenv("BUILDER_URL", f"http://127.0.0.1:{b.server_address[1]}")
    fc = FakeComfy(TMP / "images" / ".staging")
    srv, ws = fc.serve(), fc.serve_ws()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    context.comfy_client = comfy.Client(url)
    # the engine's own connection to ComfyShelf, which says whether it is there (routes/manager.py _up)
    from app import engines as engines_mod
    from app.monitor import Monitor
    live = Monitor(url, "shelf-test", ws_url=f"ws://127.0.0.1:{ws.socket.getsockname()[1]}/ws")
    monkeypatch.setattr(engines_mod.machine.first, "monitor", live)
    monkeypatch.setattr(engines_mod.machine.first, "silent_since", 0.0)  # answering, whatever a test before left it as
    live.start()
    try:
        with TestClient(web.app) as c:
            for _ in range(PATIENT):
                if live.connected:
                    break
                time.sleep(0.05)
            e = c.get("/api/manager/engine").json()
            first = engines_mod.machine.first
            assert e["comfyui"] == "v0.47.2" and e["running"]["up"], (e["running"], first.silent_since, first.monitor is live, live.connected)
            assert [(p["dir"], p["notes"], p["loaded"]) for p in e["packs"]] == [("ComfyUI-Impact-Pack", ["FaceDetailer"], True)]
            assert e["pending"] == {"known": True, "comfyui": None, "added": [], "removed": [], "changed": []}
            assert c.post("/api/manager/packs", json={"url": "https://github.com/someone/Math", "commit": sha}).status_code == 200
            assert c.post("/api/manager/packs", json={"url": "https://github.com/someone/math.git", "commit": sha}).status_code == 400
            assert c.put("/api/manager/comfyui", json={"version": "v0.48.0"}).status_code == 200
            assert c.put("/api/manager/comfyui", json={"version": "v 1"}).status_code == 400
            p = c.get("/api/manager/engine").json()["pending"]
            assert p["added"] == ["https://github.com/someone/Math"] and p["comfyui"] == ["v0.47.2", "v0.48.0"]
            assert c.delete("/api/manager/packs", params={"url": "https://github.com/someone/Math"}).status_code == 200
            assert c.post("/api/manager/apply").status_code == 200 and builds == ["/build"]
            r = c.post("/api/manager/apply")
            assert r.status_code == 400 and "already running" in r.json()["detail"]
            assert c.get("/api/manager/build").json()["step"] == "building"
            assert c.get("/api/manager/downloads").json() == []
            assert c.get("/api/manager/engine-log").json()["text"].endswith("Starting server\n")
            assert c.post("/api/manager/free").json() == {"ok": True} and fc.freed
            assert c.post("/api/manager/downloads", json={"url": "https://example.com/x.safetensors", "folder": "../up"}).status_code == 400
    finally:
        srv.shutdown(); b.shutdown(); ws.shutdown(); live.stop()


def test_importing_a_comfyui_asks_the_builder(monkeypatch):
    """The Manager's Import: what bringing in a folder would do, then doing it (the builder, a stand-in here)."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs, urlsplit
    import app.web as web
    seen = []

    class Builder(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/import/find"):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"folders": ["/srv/ComfyUI"]}')
                return
            folder = parse_qs(urlsplit(self.path).query)["folder"][0]
            body = {"comfyui": "yes", "models": "copy", "models_size": "212G", "models_files": "340", "images": "link",
                    "images_size": "3.1G", "images_files": "2210", "free": "90G", "workflows": "12", "packs": "7"} \
                if folder == "/srv/ComfyUI" else {"comfyui": "no"}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def do_POST(self):
            seen.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            self.send_response(202)
            self.end_headers()
            self.wfile.write(b'{"started": true}')

        def log_message(self, *a):
            pass

    b = ThreadingHTTPServer(("127.0.0.1", 0), Builder)
    threading.Thread(target=b.serve_forever, daemon=True).start()
    monkeypatch.setenv("BUILDER_URL", f"http://127.0.0.1:{b.server_address[1]}")
    try:
        with TestClient(web.app) as c:
            r = c.get("/api/manager/import", params={"folder": " /srv/ComfyUI "}).json()
            assert r["comfyui"] and r["models"] == "copy" and r["models_files"] == 340 and r["packs"] == 7
            assert c.get("/api/manager/import", params={"folder": "/srv/nothing"}).json() == {"comfyui": False, "models": "none", "images": "none",
                "models_size": None, "models_files": None, "images_size": None, "images_files": None, "free": None, "workflows": 0, "packs": 0, "done": False}
            assert c.post("/api/manager/import", json={"folder": "/srv/ComfyUI"}).json() == {"ok": True}
            assert seen == [{"folder": "/srv/ComfyUI"}]
            assert c.post("/api/manager/import", json={}).status_code == 422
            assert c.get("/api/manager/import/offer").json() == {"offer": True, "folders": ["/srv/ComfyUI"]}
            assert c.post("/api/manager/import/offer", json={"offered": True}).json() == {"ok": True}
            assert c.get("/api/manager/import/offer").json() == {"offer": False, "folders": []}  # once
    finally:
        b.shutdown()


def test_templates_of_our_own_beside_the_engines(monkeypatch, tmp_path):
    """Templates in folders (ComfyShelf's, yours): listed by group with their thumbnails, opened, saved."""
    import app.web as web
    from app import templates
    shipped = tmp_path / "shipped"
    (shipped / "Upscaling").mkdir(parents=True)
    (shipped / "simple_image.json").write_text(json.dumps({"nodes": [], "extra": {"shelf": {"title": "A simple image", "tags": ["Image"]}}}))
    (shipped / "simple_image.webp").write_bytes(b"pic")
    (shipped / "Upscaling" / "2x.json").write_text(json.dumps({"nodes": []}))
    (shipped / "broken.json").write_text("{")
    monkeypatch.setattr(templates, "APP", shipped)
    from app import extensions
    monkeypatch.setattr(extensions, "folders", lambda name: [])  # (our extensions bring templates of their own: not these)
    with TestClient(web.app) as c:
        local = c.get("/api/canvas/templates").json()["local"]
        assert [(g["title"], [t["title"] for t in g["templates"]]) for g in local] == [("ComfyShelf", ["A simple image"]), ("ComfyShelf: Upscaling", ["2x"])]
        first = local[0]["templates"][0]
        assert c.get("/api/canvas/template", params={"path": first["thumb"]}).content == b"pic"
        assert c.get("/api/canvas/template", params={"path": first["path"]}).json()["extra"]["shelf"]["tags"] == ["Image"]
        assert c.get("/api/canvas/template", params={"path": "local:shelf/../secrets.json"}).status_code == 404
        p = c.post("/api/canvas/templates", json={"name": "My portrait", "workflow": {"nodes": [], "extra": {"ds": 1}}}).json()["path"]
        assert p == "local:mine/My portrait.json"
        mine = c.get("/api/canvas/template", params={"path": p}).json()
        assert mine["extra"] == {"ds": 1, "shelf": {"title": "My portrait", "description": ""}}
        assert c.get("/api/canvas/templates").json()["local"][-1]["title"] == "Yours"


def test_the_engine_started_and_stopped_through_the_builder(monkeypatch):
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import app.web as web
    asked = []

    class Builder(BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append(self.path)
            self.send_response(202)
            self.end_headers()
            self.wfile.write(b'{"started": true}')

        def log_message(self, *a):
            pass

    b = ThreadingHTTPServer(("127.0.0.1", 0), Builder)
    threading.Thread(target=b.serve_forever, daemon=True).start()
    monkeypatch.setenv("BUILDER_URL", f"http://127.0.0.1:{b.server_address[1]}")
    try:
        with TestClient(web.app) as c:
            assert c.post("/api/manager/engine/stop").json() == {"ok": True}
            assert c.post("/api/manager/engine/start").json() == {"ok": True}
            assert c.post("/api/manager/engine/explode").status_code == 422
            assert asked == ["/engine/stop", "/engine/start"]
    finally:
        b.shutdown()


def test_access_an_optional_password(monkeypatch):
    """The first visit asks (once); root's password then guards everything but signing in; changing or removing
    it needs the current one; ./shelf password removes it and the page asks again."""
    import app.web as web
    from app import access
    monkeypatch.setattr("app.routes.access._slow", lambda: None)  # wrong guesses wait; not here
    access.forget()
    try:
        with TestClient(web.app) as c:
            a = c.get("/api/access").json()
            assert (a["protected"], a["signed_in"], a["asked"], a["user"]["name"], a["profile"]["name"], a["level"]) == (False, True, False, "root", "root", "local")
            assert c.post("/api/access/open").json() == {"ok": True}
            assert c.get("/api/access").json()["asked"] and c.get("/api/jobs").status_code == 200
            assert c.put("/api/access/password", json={"password": "abc"}).status_code == 400  # too short
            assert c.put("/api/access/password", json={"password": "s3cret-pw!"}).json() == {"ok": True}
            assert c.get("/api/jobs").status_code == 200  # who set it stays signed in
            assert "s3cret" not in (TMP / "data" / "access.json").read_text()
            mine = c.cookies.get(access.COOKIE)
            c.cookies.clear()  # another browser
            a = c.get("/api/access").json()
            assert (a["protected"], a["signed_in"], a["asked"], a["user"]) == (True, False, True, None)
            assert c.get("/api/jobs").status_code == 401 and c.get("/api/access/reach").status_code == 401
            assert c.post("/api/access/sign-in", json={"name": "root", "password": "nope"}).status_code == 401
            assert c.post("/api/access/sign-in", json={"name": "root", "password": "s3cret-pw!"}).json() == {"ok": True}
            assert c.get("/api/jobs").status_code == 200
            c.cookies.set(access.COOKIE, "1.0.9999999999.forged")
            assert c.get("/api/jobs").status_code == 401
            c.cookies.set(access.COOKIE, mine)
            assert c.put("/api/access/password", json={"password": None, "current": "wrong"}).status_code == 401
            assert c.put("/api/access/password", json={"password": "n3w-0ne-pw", "current": "s3cret-pw!"}).status_code == 200
            assert c.post("/api/access/sign-out").json() == {"ok": True}
            c.cookies.clear()
            assert c.get("/api/jobs").status_code == 401
            access.forget()  # ./shelf password
            assert c.get("/api/access").json()["protected"] is False and c.get("/api/access").json()["asked"] is False
            assert c.get("/api/jobs").status_code == 200
    finally:
        access.forget()


def test_on_docker_desktop_this_machine_is_its_ports_forwarder_while_the_page_is_its_alone(monkeypatch):
    """Docker Desktop hides who sent a request: every one comes through its port's forwarder (compose.desktop.yml),
    from a private address. On this machine only, that port is this computer's alone: the forwarder is this machine,
    and a tunnel there names its visitor. With other devices let in, it is a device like any (never root's own)."""
    from app import access
    door = "172.18.0.3"
    monkeypatch.setattr(access, "level", lambda: "local")
    assert not access.on_this_machine(door)  # Linux: a private address is another device
    monkeypatch.setenv("SHELF_DESKTOP", "1")
    assert access.on_this_machine(door) and access.on_this_machine("127.0.0.1")
    assert access.client_ip({"x-real-ip": door, "x-forwarded-for": "8.8.4.4"}, "127.0.0.1") == "8.8.4.4"  # a tunnel on this computer
    assert not access.reachable("8.8.4.4")
    for lv in ("lan", "everywhere"):
        monkeypatch.setattr(access, "level", lambda lv=lv: lv)
        assert not access.on_this_machine(door) and access.reachable(door)
        assert access.client_ip({"x-real-ip": door, "x-forwarded-for": "127.0.0.1"}, "127.0.0.1") == door  # a device's own claim
    from app import tunnel
    assert all("host.docker.internal" in a for a in tunnel.agents())  # ngrok's agent: on the computer, not in the containers' network


def test_reach_through_a_tunnel(monkeypatch):
    """ngrok brings outside visitors in as this machine: the address it names decides, and only "everywhere" lets
    a public one in. Its tunnel to the page's port is the page's address from outside."""
    import io
    from app import access, tunnel
    ip = access.client_ip
    assert ip({"x-real-ip": "127.0.0.1", "x-forwarded-for": "10.0.0.5, 8.8.4.4"}, "127.0.0.1") == "8.8.4.4"  # the tunnel's word, not the visitor's
    assert ip({"x-real-ip": "192.168.0.7"}, "127.0.0.1") == "192.168.0.7" and ip({}, "testclient") == "testclient"
    assert ip({"x-real-ip": "203.0.113.9", "x-forwarded-for": "192.168.0.7"}, "127.0.0.1") == "203.0.113.9"  # no tunnel: a visitor's own claim is not believed
    assert access.from_here("100.101.102.103") and access.from_here("fd7a:115c:a1e0::1") and not access.from_here("100.128.0.1")  # a tailnet: your devices
    for lv, public, lan, name in (("local", False, True, True), ("lan", False, True, False), ("everywhere", True, True, True)):
        monkeypatch.setattr(access, "level", lambda lv=lv: lv)
        assert access.reachable(ip({"x-forwarded-for": "100.101.102.103"}, "127.0.0.1"))  # your Tailscale devices, at every reach (docs: Access)
        assert (access.reachable("8.8.4.4"), access.reachable("192.168.0.7"), access.reachable("testclient")) == (public, lan, name)
    monkeypatch.setenv("WEB_PORT", "8865")
    reply = {"tunnels": [{"public_url": "http://ab12.ngrok-free.app", "config": {"addr": "http://localhost:8865"}},
                         {"public_url": "https://ab12.ngrok-free.app", "config": {"addr": "http://localhost:8865"}},
                         {"public_url": "https://other.ngrok-free.app", "config": {"addr": "http://localhost:3000"}}]}
    monkeypatch.setattr(tunnel.urllib.request, "urlopen", lambda url, timeout=0: io.BytesIO(json.dumps(reply).encode()))
    assert tunnel.public_url() == "https://ab12.ngrok-free.app"

    def down(url, timeout=0):
        raise OSError("refused")
    monkeypatch.setattr(tunnel.urllib.request, "urlopen", down)
    assert tunnel.public_url() is None  # no ngrok: nothing to show


def test_users_and_spaces(monkeypatch):
    """root makes users (a one-time password each, their own space) and shared spaces; a user sees their own
    images and the shared spaces given to them; root looks into every space but adds only to its own and the
    shared ones; the guest comes in without a password only when the page is open to everywhere, within limits."""
    import app.web as web
    from app import access, jobqueue
    from tests.samples import graph, write_png
    monkeypatch.setattr("app.routes.access._slow", lambda: None)
    access.forget()
    _fresh_queue()
    out = TMP / "images"
    dbc = db.connect()
    dbc.execute("DELETE FROM users"); dbc.execute("DELETE FROM profiles"); dbc.execute("DELETE FROM user_profiles"); dbc.commit()
    access.setup()
    from app import users

    def queue_as(c, g):  # what a route does for the browser signed in as c: the job in its space
        token = users.who.set(access.resolve(c.cookies.get(access.COOKIE)))
        try:
            return jobqueue.add(db.connect(), g)
        finally:
            users.who.reset(token)

    try:
        with TestClient(web.app) as c:
            assert c.get("/api/users").status_code == 200  # root, signed in by default (no password)
            assert c.put("/api/access/password", json={"password": "r00t-passw"}).json() == {"ok": True}
            # a user, with a one-time password; a shared space given to them
            r = c.post("/api/users", json={"name": "Alice"}).json()
            alice_pw = r["password"]
            assert r["user"]["name"] == "Alice" and r["user"]["must_set"] and (out / ":alice:").is_dir()
            assert c.post("/api/users", json={"name": "alice"}).status_code == 400  # taken
            family = c.post("/api/profiles", json={"name": "Family"}).json()
            assert (out / "family").is_dir()
            with users.acting(db.connect(), family["id"]):  # work with no request behind it, done in a space (auto.py)
                assert users.profile_id() == family["id"] and users.current().root and users.current().can_add
            with users.acting(db.connect(), users.own_profile(db.connect(), users.user_by_name(db.connect(), "alice"))["id"]):
                assert users.current().user["name"] == "Alice" and users.current().can_add
            assert users.current() is None
            assert c.put(f"/api/profiles/{family['id']}/users", json={"user_id": r["user"]["id"], "on": True}).json() == {"ok": True}
            names = {p["name"]: p for p in c.get("/api/access").json()["profiles"]}
            assert set(names) == {"root", "Alice", "Family", "guest"} and names["Alice"]["own"] and not names["Family"]["own"]
            assert names["Family"]["users"] == ["Alice"]
            root_cookie = c.cookies.get(access.COOKIE)
            # images in each space: filed by folder
            assert c.post("/api/profiles", json={"name": ":Family:"}).status_code == 400  # looks like a user's own
            write_png(out / ":alice:" / "a.png", graph(seed=1), label="alice")
            write_png(out / "family" / "f.png", graph(seed=2), label="family")
            write_png(out / "r.png", graph(seed=3), label="root")
            c.post("/api/jobs/scan"); _wait(c)
            seen = lambda: sorted(Path(i["path"]).name for i in c.get("/api/images", params={"limit": 1000}).json()["items"])
            assert "a.png" not in seen() and "f.png" not in seen() and "r.png" in seen()  # root's own space
            assert c.put("/api/access/profile", json={"id": names["Alice"]["id"]}).json() == {"ok": True}  # root looks into Alice's
            assert seen() == ["a.png"]
            aid = c.get("/api/images", params={"limit": 1}).json()["items"][0]["id"]
            assert c.get("/api/access").json()["can_add"] is False
            with pytest.raises(PermissionError):  # ...but adds nothing there
                queue_as(c, graph(seed=9))
            assert c.put("/api/access/profile", json={"id": names["Family"]["id"]}).json() == {"ok": True}
            assert seen() == ["f.png"] and c.get("/api/access").json()["can_add"] is True
            # a creation moves to another space of yours (spaces.py): yours to move to are the spaces you may add to
            adds = {p["id"]: p["adds"] for p in c.get("/api/access").json()["profiles"]}
            assert adds[names["root"]["id"]] and adds[names["Family"]["id"]] and not adds[names["Alice"]["id"]]
            go = lambda ids, to: c.post("/api/spaces/move", json={"ids": ids, "to": to})  # noqa: E731
            assert c.put("/api/access/profile", json={"id": names["root"]["id"]}).json() == {"ok": True}
            mine = next(i for i in c.get("/api/images", params={"limit": 1000}).json()["items"] if Path(i["path"]).name == "r.png")
            rid = mine["id"]
            rsha = db.connect().execute("SELECT sha256 FROM images WHERE id = ?", (rid,)).fetchone()[0]
            assert c.put("/api/attributes/collection/values", json={"images": [rid], "value": "trips/rome"}).status_code == 200
            assert c.put("/api/attributes/tags/values", json={"images": [rid], "value": ["sunny"]}).status_code == 200
            assert go([rid], names["Alice"]["id"]).status_code == 403   # another user's own: nobody else adds there
            assert go([rid], names["root"]["id"]).status_code == 403    # where it is
            assert go([rid], names["Family"]["id"]).json() == {"moved": 1, "skipped": []}
            assert c.get(f"/api/images/{rid}").status_code == 404 and go([rid], names["Family"]["id"]).json()["moved"] == 0  # no longer here
            assert c.put("/api/access/profile", json={"id": names["Family"]["id"]}).json() == {"ok": True}
            assert c.get(f"/api/images/{rid}").status_code == 200
            there = db.connect().execute("SELECT path FROM images WHERE id = ?", (rid,)).fetchone()[0]
            assert there.startswith(str(out / "family") + "/") and "/trips/rome/" in there and Path(there).is_file()  # filed in that space, its collection kept
            given = lambda space: sorted((r["attr"], r["value"]) for r in db.connect().execute(  # noqa: E731
                "SELECT attr, value FROM attribute_values WHERE profile = ? AND kind = 'image' AND target = ? AND attr IN ('collection', 'tags')", (space, rsha)))
            assert given(names["Family"]["id"]) == [("collection", "trips/rome"), ("tags", "sunny")] and given(names["root"]["id"]) == []
            assert go([rid], names["root"]["id"]).json() == {"moved": 1, "skipped": []}  # and back
            assert given(names["root"]["id"]) == [("collection", "trips/rome"), ("tags", "sunny")] and seen() == ["f.png"]
            assert c.put("/api/access/profile", json={"id": names["Alice"]["id"]}).json() == {"ok": True}
            assert go([aid], names["root"]["id"]).status_code == 403    # root in Alice's own space: looks, and takes nothing out
            assert c.put("/api/access/profile", json={"id": names["Family"]["id"]}).json() == {"ok": True}
            assert c.get(f"/api/images/{aid}").status_code == 404  # another space's image: not here
            wf = {"nodes": [], "extra": {}}
            assert c.post("/api/canvas/templates", json={"name": "Shared look", "workflow": wf}).status_code == 200
            assert c.post("/api/canvas/templates", json={"name": "Shared look", "workflow": wf}).status_code == 200  # root replaces it
            # Alice: the one-time password must be replaced; her own space and Family, not root's
            c.cookies.clear()
            assert c.post("/api/access/sign-in", json={"name": "alice", "password": "nope"}).status_code == 401
            assert c.post("/api/access/sign-in", json={"name": "alice", "password": alice_pw}).json() == {"ok": True}
            a = c.get("/api/access").json()
            assert a["user"]["must_set"] and [p["name"] for p in a["profiles"]] == ["Alice", "Family"]
            assert c.put("/api/access/password", json={"password": "alice-own"}).json() == {"ok": True}  # no current needed yet
            assert c.get("/api/access").json()["user"]["must_set"] is False
            # the templates are everyone's: she adds her own, and replaces none that someone else saved
            r = c.post("/api/canvas/templates", json={"name": "Shared look", "workflow": {"nodes": [1], "extra": {}}})
            assert r.status_code == 409 and r.json()["detail"] == "A template named 'Shared look' already exists. Choose another name."
            assert c.post("/api/canvas/templates", json={"name": "Alice look", "workflow": wf}).status_code == 200
            assert seen() == ["a.png"]
            assert sum(x["n"] for x in c.get("/api/labels").json()["collections"]) == 1  # her space's collections, no one else's
            # the same prompt is in three spaces: the name and tags she gives it are her space's alone
            mine = c.get("/api/images", params={"limit": 1}).json()["items"][0]
            assert label(c, prompts=[mine["prompt_hash"]], collection="alice/cafe", tags=["hers"]).json() == {"ok": True}
            got = c.get("/api/images", params={"limit": 1}).json()["items"][0]
            assert (got["collection"], got["tags"], got["prompt_alias"]) == ("alice/cafe", ["hers"], "alice/cafe")
            assert Path(got["path"]).parent == Path("images/alice/cafe")  # filed in her space
            assert c.post("/api/images/rate", json={"ids": [mine["id"]], "stars": 5}).json()["rated"] == 1  # her stars: her space's too
            assert c.put("/api/access/profile", json={"id": names["root"]["id"]}).status_code == 404  # not hers
            assert c.put("/api/access/profile", json={"id": names["Family"]["id"]}).json() == {"ok": True}
            assert seen() == ["f.png"]
            there = c.get("/api/images", params={"limit": 1}).json()["items"][0]
            assert there["prompt_hash"] == mine["prompt_hash"] and (there["collection"], there["tags"], there["prompt_alias"]) == ("default", [], None)
            assert [tuple(r) for r in db.connect().execute("SELECT profile, value FROM attribute_values WHERE attr = 'stars' AND target LIKE ?", (mine["v"] + "%",))] == [(names["Alice"]["id"], 5)]
            assert "alice/cafe" not in str(c.get("/api/labels").json()) and "alice/cafe" not in str(c.get("/api/facets").json())
            assert c.get("/api/users").status_code == 403 and c.put("/api/prefs", json={"key": "library.scan.min_age", "value": 5}).status_code == 403
            assert c.put("/api/access/reach", json={"level": "everywhere"}).status_code == 403
            # her job goes to the space she is in: saved under its folder of the staging folder
            pid = queue_as(c, graph(seed=5))
            row = db.connect().execute("SELECT profile, user, graph FROM queue WHERE id = ?", (pid,)).fetchone()
            assert row["profile"] == names["Family"]["id"] and row["user"] == a["user"]["id"]
            assert all(n["inputs"]["filename_prefix"].startswith("family/") for n in json.loads(row["graph"]).values() if n["class_type"] == "SaveImage")
            assert [j["id"] for j in c.get("/api/queue").json()["pending"]] == [pid]
            assert [j["id"] for j in c.get("/api/queue").json()["pending"]] == [pid]
            assert c.get(f"/api/canvas/run/{pid}").status_code == 200  # her job: hers to follow
            assert c.get("/api/manager/engine-log").status_code == 403 and c.post("/api/manager/engine/stop").status_code == 403  # root's
            assert c.get("/api/jobs").json()["log"] == []  # the log names every space's files: root's
            # the guest: only when the page is open to everywhere and root said so
            assert c.post("/api/access/sign-in/guest").status_code == 403
            c.cookies.set(access.COOKIE, root_cookie)
            monkeypatch.setattr("app.manager.set_remote", lambda on: None)
            assert c.put("/api/access/reach", json={"level": "everywhere"}).json() == {"ok": True}
            assert c.get("/api/access").json()["guest"] is False
            assert c.put("/api/prefs", json={"key": "access.guest.on", "value": True}).status_code == 200
            assert c.put("/api/prefs", json={"key": "access.guest.max_waiting", "value": 1}).status_code == 200
            assert c.get("/api/access").json()["guest"] is True
            assert c.get("/api/queue").json()["pending"][0].get("space") == "Family"  # root sees whose
            c.cookies.clear()
            assert c.post("/api/access/sign-in/guest").json() == {"ok": True}
            g = c.get("/api/access").json()
            assert g["user"]["role"] == "guest" and [p["name"] for p in g["profiles"]] == ["guest"]
            assert c.get("/api/queue").json()["pending"] == []  # Alice's job: not the guest's to see
            q = c.get("/api/queue").json()  # nor that anything waits or runs, nor when: only their own jobs exist for them
            assert q["running"] == [] and q["total"] == 0 and q["done_at"] is None
            from app import jobqueue as jq
            jq.done_count += 3  # jobs of other spaces ended meanwhile: not counted for the guest
            st = c.get("/api/comfy/status").json()
            assert (st["running"], st["pending"], st["finished_now"]) == (0, 0, 0)
            assert c.post("/api/queue/move", json={"ids": [pid], "to": "top"}).status_code == 403
            assert c.post("/api/queue/clear").status_code == 403  # the guest; a user clears their own (below)
            assert c.get(f"/api/canvas/run/{pid}").status_code == 404  # nor to follow, stop or preview
            assert c.post("/api/comfy/interrupt", json={"prompt_id": pid}).status_code == 403
            queue_as(c, graph(seed=6))
            with pytest.raises(PermissionError):  # one waiting at once
                queue_as(c, graph(seed=7))
            assert c.put("/api/access/password", json={"password": "x"}).status_code == 403
            # another space's job, by its id: not to read, copy, label or build a task from
            assert c.get(f"/api/comfy/task/{pid}").status_code == 400
            assert c.get("/api/gen/template", params={"task": pid}).status_code == 400
            r = c.post("/api/gen/plan", json={"task_ids": [pid]})
            assert r.status_code == 400 or r.json()["images"] == 0, r.text
            assert label(c, jobs=[pid], collection="mine-now").status_code == 200  # nothing of hers changed
            assert not db.connect().execute("SELECT 1 FROM attribute_values WHERE value = 'mine-now'").fetchone()
            # what is the machine's, or everyone's: not the guest's, nor any user's but root
            for method, path, body in (("put", "/api/workflows/shelve", {"path": "x.json", "family": "../../data"}), ("put", "/api/models/family", {"file": "a", "family": None}),
                                       ("get", "/api/manager/queue-import", None), ("get", "/api/manager/build", None), ("get", "/api/manager/engine", None),
                                       ("get", "/api/manager/catalog", None), ("put", "/api/queue/paused", {"paused": True})):
                assert getattr(c, method)(path, **({"json": body} if body else {})).status_code == 403, path
            for method, path, body in (("post", "/api/queue/stop", None), ("put", "/api/aliases", {"kind": "model", "name": "m", "alias": "x"}),
                                       ("put", "/api/notes", {"kind": "model", "name": "m", "note": "x"}), ("put", "/api/prefs", {"key": "new_task.seeds.random_count", "value": 3}),
                                       ("post", "/api/jobs/scan", None), ("put", "/api/canvas/workflow", {"path": "g.json", "workflow": {}})):
                assert getattr(c, method)(path, **({"json": body} if body else {})).status_code == 403, path
            assert c.get("/api/manager/downloads").json() == [] and c.get("/api/manager/import/offer").json()["offer"] is False
            assert c.get("/api/canvas/view", params={"filename": "shelf-0000.png", "type": "input"}).status_code == 404  # an engine file that is not its space's
            gone = c.cookies.get(access.COOKIE)
            assert c.post("/api/access/sign-out").json() == {"ok": True}
            c.cookies.set(access.COOKIE, gone)
            assert c.get("/api/jobs").status_code == 401  # signed out: a copy of the cookie opens nothing
            c.cookies.set(access.COOKIE, root_cookie)
            assert c.put("/api/access/reach", json={"level": "local"}).json() == {"ok": True}
            c.cookies.clear()
            assert c.post("/api/access/sign-in/guest").status_code == 403
            assert c.get("/api/jobs").status_code == 401  # the guest's old session is over too
    finally:
        access.forget()
        prefs.put("access.guest.on", None)
        prefs.put("access.where.level", None)
        access.leave_open()


def test_bringing_in_another_comfyuis_queue():
    """The jobs waiting in another ComfyUI (its Queue Manager's here) queued on the engine, in their order, once."""
    _fresh_queue()
    from app import jobqueue
    jobqueue.set_paused(db.connect(), True)  # the jobs stay in line: the test looks at them there
    import app.web as web
    from app import comfy, context, queue_import
    from tests.fake_comfy import FakeComfy
    old, here = FakeComfy(TMP / "old-out"), FakeComfy(TMP / "images" / "output")
    old.paused = here.paused = True
    old.manager = True
    s1, s2 = old.serve(), here.serve()
    url = f"http://127.0.0.1:{s1.server_address[1]}"
    for n in range(3):
        old.pending.append((float(n), f"job-{n}", {"1": {"class_type": "EmptyImage", "inputs": {"width": 8 + n}}},
                            {"client_id": "page", "db_id": n, "extra_pnginfo": {"workflow": {"n": n}}}))
    old.pending.append((3.0, "job-gguf", {"1": {"class_type": "UnetLoaderGGUF", "inputs": {}}}, {"db_id": 3}))  # its pack isn't here
    context.comfy_client = comfy.Client(f"http://127.0.0.1:{s2.server_address[1]}")
    try:
        with TestClient(web.app) as c:
            chk = c.get("/api/manager/queue-import", params={"url": url}).json()
            assert chk["manager"] and chk["manager_pending"] == 4 and chk["comfyui"] == 0
            assert c.post("/api/manager/queue-import", json={"url": url, "source": "manager"}).json() == {"ok": True}
            for _ in range(PATIENT):
                st = c.get("/api/manager/queue-import/state").json()
                if not st["running"]:
                    break
                time.sleep(0.05)
            assert (st["total"], st["added"], st["lacking"], st["failed"], st["missing"]) == (4, 3, 1, 0, {"UnetLoaderGGUF": 1}), st  # that one not even sent
            from app import jobqueue
            waiting = jobqueue.waiting(db.connect())
            assert [json.loads(r["graph"])["1"]["inputs"]["width"] for r in waiting] == [8, 9, 10]  # in their order, in our queue
            assert [json.loads(r["extra"])["extra_pnginfo"]["workflow"]["n"] for r in waiting] == [0, 1, 2]
            assert all(r["source"] == "import" for r in waiting) and here.received == []  # nothing handed over yet: paused
            c.post("/api/manager/queue-import", json={"url": url, "source": "manager"})
            for _ in range(PATIENT):
                st = c.get("/api/manager/queue-import/state").json()
                if not st["running"]:
                    break
                time.sleep(0.05)
            assert (st["added"], st["skipped"]) == (0, 3) and len(jobqueue.waiting(db.connect())) == 3  # once
            queue_import._brought = None  # the app restarted: still once
            c.post("/api/manager/queue-import", json={"url": url, "source": "manager"})
            for _ in range(PATIENT):
                st = c.get("/api/manager/queue-import/state").json()
                if not st["running"]:
                    break
                time.sleep(0.05)
            assert st["skipped"] == 3 and len(jobqueue.waiting(db.connect())) == 3
            queue_import._brought = set()  # brought by an earlier version (ids not kept): still waiting here, still once
            c.post("/api/manager/queue-import", json={"url": url, "source": "manager"})
            for _ in range(PATIENT):
                st = c.get("/api/manager/queue-import/state").json()
                if not st["running"]:
                    break
                time.sleep(0.05)
            assert st["skipped"] == 3 and len(jobqueue.waiting(db.connect())) == 3
            assert c.get("/api/manager/queue-import", params={"url": "http://127.0.0.1:1"}).status_code == 400
    finally:
        s1.shutdown(); s2.shutdown()
        queue_import._brought = set()
        queue_import._keep()


def test_collections_and_tags_on_prompts_and_images():
    """A prompt's collection and tags, an image's own over them (in full), back to the prompt's; filtering by tags
    (all or any) and by collection (with what's below it)."""
    import app.web as web
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan"); _wait(c)
        c.post("/api/jobs/watch"); _wait(c)  # what earlier tests' jobs left in the staging folder, in now (not halfway)
        items = c.get("/api/images", params={"meta": "with", "limit": 1000}).json()["items"]
        counts = {h: sum(i["prompt_hash"] == h for i in items) for h in {i["prompt_hash"] for i in items}}
        h1, h2 = sorted(counts, key=lambda h: -counts[h])[:2]
        a = [i for i in items if i["prompt_hash"] == h1]
        # left aside: images earlier tests made with labels of their own, and copies (filing a collection trashes those)
        sha = {r[0]: r[1] for r in db.connect().execute("SELECT id, sha256 FROM images")}
        firsts = {}
        for i in sorted(a, key=lambda i: i["id"]):
            firsts.setdefault(sha[i["id"]], i["id"])
        mine = {i["id"] for i in a if i["own_tags"] or i["own_collection"] or firsts[sha[i["id"]]] != i["id"]}
        a = [i for i in a if i["id"] not in mine]
        assert label(c, prompts=[h1], collection="outdoors/old town", tags=["outdoors", "Town", "town "]).json() == {"ok": True}
        assert label(c, prompts=[h2], tags=["outdoors"]).status_code == 200
        assert label(c, images=[a[0]["id"]], tags=["favourite"]).status_code == 200  # its own, in full
        got = {i["id"]: i for i in c.get("/api/images", params={"meta": "with", "limit": 1000}).json()["items"]}
        assert got[a[0]["id"]]["tags"] == ["favourite"] and got[a[0]["id"]]["own_tags"] and got[a[0]["id"]]["collection"] == "outdoors/old town"
        assert got[a[1]["id"]]["tags"] == ["outdoors", "Town"] and not got[a[1]["id"]]["own_tags"]
        ids = lambda **q: {i["id"] for i in c.get("/api/images", params={"limit": 1000, **q}).json()["items"]}
        both, any_ = ids(tag=["outdoors", "town"], tagmode="all"), ids(tag=["outdoors", "favourite"])  # any of them, unless asked for all
        assert both - mine == {i["id"] for i in a[1:]} and a[0]["id"] in any_ and both <= any_  # mine: an own collection still takes the prompt's tags
        assert ids(coll=["outdoors"]) - mine == {i["id"] for i in a} and ids(coll=["outdoors/old"]) == set()
        ov = c.get("/api/labels").json()
        assert {t["name"].lower() for t in ov["tags"]} >= {"outdoors", "town", "favourite"}
        assert {x["name"] for x in ov["collections"]} >= {"outdoors/old town", "default"}
        assert label(c, images=[a[0]["id"]], inherit=["tags"]).status_code == 200  # back to its prompt's
        assert {i["id"]: i for i in c.get("/api/images", params={"limit": 1000}).json()["items"]}[a[0]["id"]]["tags"] == ["outdoors", "Town"]
        one = lambda: {i["id"]: i for i in c.get("/api/images", params={"limit": 1000}).json()["items"]}[a[0]["id"]]
        assert label(c, images=[a[0]["id"]], collection="outdoors/market").status_code == 200  # its own collection
        assert (one()["collection"], one()["own_collection"]) == ("outdoors/market", True)
        from app import events
        events.drain()  # its file follows its collection (listeners/filing.py), and its prompt's files theirs
        assert "outdoors/market/" in one()["path"] and all("outdoors/old town/" in i["path"] for i in c.get("/api/images", params={"limit": 1000}).json()["items"] if i["id"] in {x["id"] for x in a[1:]})
        assert label(c, images=[a[0]["id"]], collection=None).status_code == 200  # cleared: its prompt's again
        assert (one()["collection"], one()["own_collection"]) == ("outdoors/old town", False)
        assert label(c, tags=["x"]).status_code == 400
        # the same through any attribute's route (app/attributes): its module gives it; a card carries the values
        put = lambda attr, **body: c.put(f"/api/attributes/{attr}/values", json=body)
        assert put("tags", images=[a[0]["id"]], value=["mine"]).status_code == 200
        assert one()["attrs"]["tags"] == {"value": ["mine"], "own": True} and one()["attrs"]["collection"] == {"value": "outdoors/old town", "own": False}
        assert put("tags", images=[a[0]["id"]], inherit=True).status_code == 200 and one()["attrs"]["tags"]["own"] is False
        assert put("collection", prompts=[h1], value="outdoors/old town").status_code == 200
        assert put("stars", images=[a[0]["id"]], value=3).status_code == 404  # not one given this way (yet)
        assert put("tags", value=["x"]).status_code == 400  # to nothing
        label(c, prompts=[h1, h2], collection=None, tags=[])


CIVITAI_MODELS = {"items": [
    {"id": 11, "name": "Cafe Style", "type": "LORA", "nsfw": False, "creator": {"username": "ana"}, "stats": {"downloadCount": 900, "thumbsUpCount": 40},
     "description": "<p>A style.</p><p>Use it <b>well</b>.</p>", "tags": ["style"],
     "modelVersions": [{"id": 111, "name": "v2", "baseModel": "SDXL 1.0", "trainedWords": ["cafestyle"], "publishedAt": "2026-11-01T00:00:00Z",
                        "files": [{"name": "cafe_style_v2.safetensors", "sizeKB": 2048, "type": "Model", "primary": True, "downloadUrl": "https://civitai.com/api/download/models/111",
                                   "hashes": {"SHA256": "ABCD"}, "metadata": {"format": "SafeTensor"}},
                                  {"name": "training.zip", "sizeKB": 10, "type": "Training Data", "downloadUrl": "https://civitai.com/api/download/models/111?type=Training"}],
                        "images": [{"url": "https://image.civitai.com/x/abc/original=true/1.jpeg", "type": "image", "nsfwLevel": 8, "width": 832, "height": 1216},
                                   {"url": "https://image.civitai.com/x/def/width=832/2.jpeg", "type": "image", "nsfwLevel": 1, "width": 832, "height": 1216,
                                    "meta": {"prompt": "a cafe", "negativePrompt": "blurry", "sampler": "Euler a", "steps": 28, "cfgScale": 5, "seed": 7}}]}]},
    {"id": 12, "name": "Not for here", "type": "Checkpoint", "nsfw": True, "modelVersions": [{"id": 121, "files": [], "images": []}]}],
    "metadata": {"nextPage": "https://civitai.com/api/v1/models?limit=24&cursor=abc"}}


def test_explorer(monkeypatch):
    """Models browsed at the sites, in one shape: cards (adult ones only when root's setting says so, and then from
    civitai.red), a model's versions with files that know their folder and whether they are here, pictures with how
    they were made; downloads by root and by the users root allowed, of the sites' own files only."""
    import app.web as web
    from app import access, explore, manager
    from app.explore import civitai, huggingface
    asked = []

    def fake_civitai(url):
        asked.append(url)
        if "imageId=100515350" in url:  # one picture, with what the site keeps beside it (A1111's words, as its page shows them)
            return {"items": [{"id": 100515350, "url": "https://image.civitai.com/x/0a1b2c3d-0000-4000-8000-00000000abcd/original=true/pic.jpeg", "type": "image", "nsfwLevel": "None",
                               "width": 896, "height": 1152, "meta": {"prompt": "beautiful girl", "negativePrompt": "lowres, bad anatomy, bad hands", "steps": 8, "cfgScale": 1.5,
                                                                      "sampler": "LCM", "seed": 124428233, "Size": "896x1152", "Model": "CyberRealisticXL_CatalystXL_V2.0_FP16_DMD2",
                                                                      "Schedule type": "Exponential", "Hires steps": 8, "Hires upscale": 1.5, "Hires upscaler": "4x_NickelbackFS_72000_G",
                                                                      "Denoising strength": 0.15}}]}
        if "modelVersionId=111" in url and "limit=200" in url:  # a version's pictures, to find one the site gave no number for
            return {"items": [{"id": 5, "url": "https://image.civitai.com/x/0a1b2c3d-0000-4000-8000-00000000abcd/width=450/5.jpeg", "type": "image", "nsfwLevel": 1,
                               "meta": {"id": 5, "meta": {"prompt": "found by its address", "steps": 4}}}]}
        if "/api/v1/images" in url:
            return {"items": CIVITAI_MODELS["items"][0]["modelVersions"][0]["images"]}
        if "/model-versions/by-hash/" in url:  # the file here is the model's older version
            return {"id": 110, "modelId": 11, "name": "v1", "baseModel": "SD 1.5", "trainedWords": ["cafe"], "model": {"name": "Cafe Style", "type": "LORA", "nsfw": False},
                    "images": CIVITAI_MODELS["items"][0]["modelVersions"][0]["images"]}
        if "/api/v1/models/11" in url:
            return CIVITAI_MODELS["items"][0]
        if "/enums" in url:
            return {"ActiveBaseModel": ["SDXL 1.0", "Flux.1 D"]}
        return CIVITAI_MODELS

    def fake_hf(url):
        asked.append(url)
        if "/api/models/black" in url:
            return {"id": "black/flux-dev", "tags": ["text-to-image", "base_model:black/flux"], "gated": "auto", "downloads": 5, "likes": 2, "lastModified": "2026-10-01",
                    "cardData": {"license": "other", "instance_prompt": "TOK"},
                    "siblings": [{"rfilename": "flux1-dev.safetensors", "size": 100}, {"rfilename": "README.md"}, {"rfilename": "vae/ae.safetensors", "lfs": {"size": 50, "sha256": "EF"}},
                                 {"rfilename": "samples/cat.png"}]}, None
        return [{"id": "black/flux-dev", "tags": ["text-to-image"], "downloads": 5, "likes": 2, "pipeline_tag": "text-to-image"}], "https://huggingface.co/api/models?cursor=zz"

    monkeypatch.setattr(civitai, "_get", fake_civitai)
    monkeypatch.setattr(huggingface, "_get", fake_hf)
    monkeypatch.setattr(civitai, "_bases", (0.0, []))
    started = []
    monkeypatch.setattr(manager, "start_download", lambda url, folder, filename=None, token=None: started.append((url, folder, filename)) or manager.Download("d1", url, folder, filename or "f"))
    (TMP / "models").mkdir(exist_ok=True)
    monkeypatch.setattr(manager, "_models_root", lambda: TMP / "models")
    (TMP / "models" / "loras").mkdir(exist_ok=True)
    (TMP / "models" / "loras" / "Cafe_Style_v2.safetensors").write_bytes(b"x")
    explore._base._have = (0.0, {})
    access.forget()
    try:
        with TestClient(web.app) as c:
            o = c.get("/api/explore/options").json()
            assert [s["id"] for s in o["sites"]] == ["civitai", "huggingface", "mine"] and o["can_download"] and not o["adult"]
            assert o["sites"][0]["bases"] == ["SDXL 1.0", "Flux.1 D"] and o["sites"][0]["examples"] and not o["sites"][1]["examples"]
            page = c.get("/api/explore/models", params={"source": "civitai", "q": "cafe", "type": "LORA", "base": "SDXL 1.0"}).json()
            assert "civitai.com/api/v1/models?" in asked[-1] and "nsfw=false" in asked[-1] and "query=cafe" in asked[-1] and "baseModels=SDXL+1.0" in asked[-1]
            assert [i["name"] for i in page["items"]] == ["Cafe Style"] and page["next"].startswith("https://civitai.com/")  # the adult one left out
            card = page["items"][0]
            assert (card["base"], card["creator"], card["downloads"], card["preview"]) == ("SDXL 1.0", "ana", 900, "https://image.civitai.com/x/def/width=450/2.jpeg")
            assert c.get("/api/explore/models", params={"source": "civitai", "after": page["next"]}).status_code == 200 and asked[-1] == page["next"]
            assert c.get("/api/explore/models", params={"source": "civitai", "after": "https://evil.example/x"}).status_code == 400  # the site's own pages only
            m = c.get("/api/explore/model", params={"source": "civitai", "id": "11"}).json()
            v = m["versions"][0]
            assert m["description"] == "A style.\nUse it well." and v["words"] == ["cafestyle"] and len(v["pictures"]) == 1
            assert [(f["name"], f["folder"], f["installed"], f["size"]) for f in v["files"]] == [("cafe_style_v2.safetensors", "loras/SDXL", "loras", 2048 * 1024)]  # into its family's folder; here already, by name
            ex = c.get("/api/explore/examples", params={"source": "civitai", "version": "111"}).json()
            assert "withMeta=true" in asked[-1]  # the site leaves out how pictures were generated unless asked
            assert {k: v for k, v in ex[0]["meta"].items() if v is not None} == {"prompt": "a cafe", "negative": "blurry", "sampler": "Euler a", "steps": 28, "cfg": 5, "seed": 7}
            # a picture a list came without details for: asked of the site by its number, where it keeps them beside the picture
            bare = civitai._own(111, civitai._pictures([{"url": "https://image.civitai.com/x/abc/original=true/31.jpeg", "type": "image", "nsfwLevel": 1},
                                                        {"url": "https://image.civitai.com/x/0a1b2c3d-0000-4000-8000-00000000abcd/original=true/pic.jpeg", "type": "image", "nsfwLevel": 1},
                                                        {"id": 9, "url": "https://image.civitai.com/x/abc/original=true/a.jpeg", "type": "image", "nsfwLevel": 1, "hasMeta": False}], False))
            assert [(p["id"], p["more"]) for p in bare] == [("31", True), ("111/0a1b2c3d-0000-4000-8000-00000000abcd", True), ("9", False)]  # its number, its address, nothing to ask
            one = c.get("/api/explore/picture/details", params={"source": "civitai", "id": "100515350"}).json()
            assert "imageId=100515350" in asked[-1] and "withMeta=true" in asked[-1] and not one["more"]
            assert {k: v for k, v in one["meta"].items() if v is not None} == {
                "prompt": "beautiful girl", "negative": "lowres, bad anatomy, bad hands", "sampler": "LCM", "scheduler": "Exponential", "steps": 8, "cfg": 1.5,
                "seed": 124428233, "size": "896x1152", "model": "CyberRealisticXL_CatalystXL_V2.0_FP16_DMD2", "hires": "1.5×, 8 steps, denoise 0.15, 4x_NickelbackFS_72000_G"}
            # ...or, with no number, among its version's pictures, by its address
            by = c.get("/api/explore/picture/details", params={"source": "civitai", "id": "111/0a1b2c3d-0000-4000-8000-00000000abcd"}).json()
            assert by["meta"]["prompt"] == "found by its address" and by["meta"]["steps"] == 4
            assert c.get("/api/explore/picture/details", params={"source": "civitai", "id": "7"}).status_code == 404  # the site has none
            assert c.get("/api/explore/picture/details", params={"source": "civitai", "id": "../x"}).status_code == 400
            assert c.get("/api/explore/picture/details", params={"source": "huggingface", "id": "1"}).status_code == 404
            hf = c.get("/api/explore/models", params={"source": "huggingface"}).json()
            assert hf["items"][0]["name"] == "flux-dev" and "filter=text-to-image" in asked[-1]
            # its picture, asked when the card shows: one kept in the repository
            pic = c.get(hf["items"][0]["preview"], follow_redirects=False)
            assert pic.status_code == 307 and pic.headers["location"] == "https://huggingface.co/black/flux-dev/resolve/main/samples/cat.png"
            hm = c.get("/api/explore/model", params={"source": "huggingface", "id": "black/flux-dev"}).json()
            assert hm["gated"] and hm["versions"][0]["words"] == ["TOK"]
            assert [(f["name"], f["folder"], f["size"]) for f in hm["versions"][0]["files"]] == [("flux1-dev.safetensors", "diffusion_models", 100), ("ae.safetensors", "vae", 50)]
            # Installed: the models here, identified at Civitai by their content (root starts it), with a newer version marked
            mine = c.get("/api/explore/models", params={"source": "mine"}).json()["items"]
            assert [(m["source"], m["name"], m["type"]) for m in mine] == [("mine", "Cafe_Style_v2.safetensors", "LoRA")]  # its kind, named as the sites name it
            from app.explore import mine as mine_mod
            assert c.post("/api/explore/identify", params={"source": "civitai"}).status_code == 404
            assert c.post("/api/explore/identify", params={"source": "mine"}).json()["running"] is True
            for _ in range(PATIENT):
                st = c.get("/api/explore/identify", params={"source": "mine"}).json()
                if not st["running"]:
                    break
                time.sleep(0.05)
            assert (st["done"], st["total"], st["found"], st["error"]) == (1, 1, 1, None)
            sha = "2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881"  # of b"x"
            assert any(f"/model-versions/by-hash/{sha.upper()}" in u for u in asked)
            card = c.get("/api/explore/models", params={"source": "mine"}).json()["items"][0]
            assert (card["source"], card["id"], card["name"], card["version"], card["note"], card["file"]) == ("civitai", "11", "Cafe Style", "v1", "Update", "loras/Cafe_Style_v2.safetensors")
            assert mine_mod.words() == {"Cafe_Style_v2.safetensors": ["cafe"]}
            n = len(asked)
            c.post("/api/explore/identify", params={"source": "mine"})  # again: nothing read or asked twice within a day
            for _ in range(PATIENT):
                if not c.get("/api/explore/identify", params={"source": "mine"}).json()["running"]:
                    break
                time.sleep(0.05)
            assert len(asked) == n
            # a picture on the canvas: the workflow the site kept; else the one its file carries; else a plain one from its prompt
            from app.routes import explore as explore_routes, canvas as canvas_routes
            from tests.test_canvas import DEFS
            monkeypatch.setattr(canvas_routes, "_defs", lambda fresh=False: DEFS)  # the engine's nodes, as the pinned ComfyUI has them
            import io as _io
            from PIL import Image as _Image, PngImagePlugin as _Png
            kept = {"nodes": [{"id": 1, "type": "KSampler", "pos": [0, 0], "size": [200, 100], "inputs": [], "outputs": [], "widgets_values": [1, "fixed", 20, 7, "euler", "normal", 1]}], "links": []}
            r = c.post("/api/explore/canvas", json={"url": "https://image.civitai.com/x/a/width=450/1.jpeg", "workflow": kept})
            r = r.json()
            assert r["full"] and r["workflow"]["nodes"][0]["type"] == "KSampler"
            info = _Png.PngInfo(); info.add_text("prompt", json.dumps({"9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "x", "images": ["8", 0]}}}))
            buf = _io.BytesIO(); _Image.new("RGB", (4, 4)).save(buf, "PNG", pnginfo=info)
            fetched = []
            monkeypatch.setattr(explore_routes, "_picture_bytes", lambda url: fetched.append(url) or buf.getvalue())
            r = c.post("/api/explore/canvas", json={"url": "https://image.civitai.com/x/a/width=450/1.jpeg"}).json()
            assert r["full"] and any(n["type"] == "SaveImage" for n in r["workflow"]["nodes"])
            monkeypatch.setattr(explore_routes, "_picture_bytes", lambda url: b"not a picture")
            fill = {"positive": "a cafe", "negative": "blurry", "steps": 28, "cfg": 5, "seed": 7, "sampler": "euler_ancestral", "width": 832, "height": 1216,
                    "checkpoint": "base.safetensors", "lora": "cafe_style_v2.safetensors"}
            r = c.post("/api/explore/canvas", json={"url": "https://image.civitai.com/x/a/width=450/1.jpeg", "fill": fill})
            assert r.status_code == 200, r.text
            r = r.json()
            types = {n["type"]: n for n in r["workflow"]["nodes"]}
            assert not r["full"] and "LoraLoader" in types and types["LoraLoader"]["widgets_values"][0] == "cafe_style_v2.safetensors"
            assert types["CheckpointLoaderSimple"]["widgets_values"][0] == "base.safetensors" and 28 in types["KSampler"]["widgets_values"]
            assert c.post("/api/explore/canvas", json={"url": "https://image.civitai.com/x/a/1.jpeg"}).status_code == 404  # nothing to go on
            # adult content: the Explorer's NSFW switch, there when root's setting allows it; civitai.red is asked then
            assert c.get("/api/explore/models", params={"source": "civitai", "nsfw": True}).json()["items"] and "civitai.com/" in asked[-1]  # not allowed: the switch does nothing
            assert c.put("/api/prefs", json={"key": "comfy.explore.adult", "value": True}).status_code == 200
            assert c.get("/api/explore/options").json()["adult"]
            assert c.get("/api/explore/models", params={"source": "civitai"}).status_code == 200 and "civitai.com/" in asked[-1] and "nsfw=false" in asked[-1]  # switch off
            page = c.get("/api/explore/models", params={"source": "civitai", "nsfw": True}).json()
            assert "civitai.red/api/v1/models?" in asked[-1] and "nsfw=true" in asked[-1] and len(page["items"]) == 2
            assert len(c.get("/api/explore/model", params={"source": "civitai", "id": "11", "nsfw": True}).json()["versions"][0]["pictures"]) == 2
            # downloads: a site's own file, by who may
            body = {"url": "https://civitai.com/api/download/models/111", "folder": "loras", "filename": "cafe.safetensors"}
            assert c.post("/api/explore/downloads", json=body).json()["id"] == "d1" and started[-1] == (body["url"], "loras", "cafe.safetensors")
            assert c.post("/api/explore/downloads", json={**body, "url": "https://example.com/x.safetensors"}).status_code == 400
            assert c.put("/api/access/password", json={"password": "r00t-passw"}).status_code == 200
            root_cookie = c.cookies.get(access.COOKIE)
            u = c.post("/api/users", json={"name": f"Dana{int(time.time()) % 100000}"}).json()
            assert u["user"]["can_download"] is False
            c.cookies.clear()
            assert c.post("/api/access/sign-in", json={"name": u["user"]["name"], "password": u["password"]}).status_code == 200
            assert c.get("/api/explore/options").json()["can_download"] is False and c.get("/api/explore/models", params={"source": "civitai"}).status_code == 200
            assert c.post("/api/explore/downloads", json=body).status_code == 403 and c.get("/api/explore/downloads").status_code == 403
            dana = c.cookies.get(access.COOKIE)
            c.cookies.set(access.COOKIE, root_cookie)
            assert c.put(f"/api/users/{u['user']['id']}", json={"can_download": True}).json() == {"ok": True}
            c.cookies.set(access.COOKIE, dana)
            assert c.get("/api/explore/options").json()["can_download"] is True and c.post("/api/explore/downloads", json=body).status_code == 200
            # what root lets a user do (limits.py): adult content, on for a user until root says no; cloud models, off until root says yes
            uid, as_ = u["user"]["id"], lambda who: c.cookies.set(access.COOKIE, who)  # noqa: E731
            assert c.get("/api/explore/options").json()["adult"] is True and c.get("/api/limits").status_code == 403  # (the columns are root's to see)
            as_(root_cookie)
            assert [x["id"] for x in c.get("/api/limits").json()] == ["download", "adult", "cloud"]
            mine = next(x for x in c.get("/api/users").json() if x["id"] == uid)
            assert mine["limits"] == {"download": True, "adult": True, "cloud": False}
            assert c.put(f"/api/users/{uid}", json={"limits": {"adult": False}}).json() == {"ok": True}
            assert c.put(f"/api/users/{uid}", json={"limits": {"flying": True}}).status_code == 400
            for k, v in (("cloud_server", "http://127.0.0.1:9/v1"), ("cloud_models", "big-one"), ("cloud", True)):
                assert c.put("/api/prefs", json={"key": f"comfy.writing.{k}", "value": v}).status_code == 200
            assert [w["file"] for w in c.get("/api/prompting").json()["writers"] if w["cloud"]] == ["cloud:big-one"]  # root: always
            as_(dana)
            assert c.get("/api/explore/options").json()["adult"] is False  # no switch is offered, and asking for it does nothing
            assert c.get("/api/explore/models", params={"source": "civitai", "nsfw": True}).status_code == 200 and "civitai.com/" in asked[-1] and "nsfw=false" in asked[-1]
            assert c.get("/api/access").json()["user"]["limits"] == {"download": True, "adult": False, "cloud": False}
            assert not [w for w in c.get("/api/prompting").json()["writers"] if w["cloud"]]  # not given to this user: never seen
            assert c.post("/api/prompting/rewrite", json={"text": "a red car", "writer": "cloud:big-one"}).status_code == 422  # nor used by its name
            as_(root_cookie)
            assert c.put(f"/api/users/{uid}", json={"limits": {"cloud": True}}).json() == {"ok": True}
            as_(dana)
            assert [w["file"] for w in c.get("/api/prompting").json()["writers"] if w["cloud"]] == ["cloud:big-one"]
            c.cookies.set(access.COOKIE, root_cookie)
            for k, v in (("cloud", False), ("cloud_server", ""), ("cloud_models", "")):
                c.put("/api/prefs", json={"key": f"comfy.writing.{k}", "value": v})
    finally:
        access.forget()
        prefs.put("comfy.explore.adult", None)


@pytest.fixture
def own_attributes_gone():
    """The attributes a test defines are gone after it, passed or not: left behind, they fail the tests after it."""
    yield
    import app.web as web
    with TestClient(web.app) as c:
        for a in c.get("/api/attributes").json()["attributes"]:
            if a["custom"]:
                c.delete(f"/api/attributes/{a['id']}")


def test_attributes_of_ones_own(own_attributes_gone):
    """Root defines an attribute (Settings > Image attributes): it filters, lists its values, is given to images or
    their prompts, travels with a job, shows where each user puts it, and goes with its values. A module off leaves."""
    import app.web as web
    from app import attributes
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan"); _wait(c)
        assert c.post("/api/attributes", json={"label": "Style", "type": "choice", "choices": ["anime", "photo"], "on_prompt": True}).json() == {"id": "style"}
        assert c.post("/api/attributes", json={"label": "style", "type": "text"}).status_code == 400  # that name is taken
        assert c.post("/api/attributes", json={"label": "Mood", "type": "choice"}).status_code == 400  # a choice needs choices
        assert c.post("/api/attributes", json={"label": "Age", "type": "rating", "min": 1, "max": 3}).json() == {"id": "age"}
        assert c.post("/api/attributes", json={"label": "Weight", "type": "number", "min": 0}).json() == {"id": "weight"}
        for word in ("Limit", "Sort", "Seeds", "Tagmode", "Q"):  # a word the address uses: given another id, never read as a filter
            got = c.post("/api/attributes", json={"label": word, "type": "text"}).json()["id"]
            assert got != word.lower() and c.get("/api/images", params={"limit": 1}).json()["total"] > 1
            assert c.delete(f"/api/attributes/{got}").status_code == 200
        o = c.get("/api/attributes").json()
        style = next(a for a in o["attributes"] if a["id"] == "style")
        assert style["custom"] and style["settable"] and style["filter"] and style["show"]["sidebar"] is not None
        items = c.get("/api/images", params={"meta": "with", "limit": 1000}).json()["items"]
        # a second prompt with several images, picked on purpose: one of them gets a value of its own below
        one = items[0]
        other = next(i for i in items if i["prompt_hash"] != one["prompt_hash"] and sum(j["prompt_hash"] == i["prompt_hash"] for j in items) > 1)
        assert c.put("/api/attributes/style/values", json={"prompts": [one["prompt_hash"]], "value": "anime"}).status_code == 200
        assert c.put("/api/attributes/style/values", json={"images": [other["id"]], "value": "cubist"}).status_code == 400  # not a choice
        assert c.put("/api/attributes/style/values", json={"images": [other["id"]], "value": "photo"}).status_code == 200
        assert c.put("/api/attributes/age/values", json={"images": [other["id"]], "value": 4}).status_code == 400  # above its max
        assert c.put("/api/attributes/age/values", json={"prompts": [other["prompt_hash"]], "value": 2}).status_code == 400  # given to images only
        assert c.put("/api/attributes/weight/values", json={"images": [other["id"]], "value": "nan"}).status_code == 400
        assert "at least 0" in c.put("/api/attributes/weight/values", json={"images": [other["id"]], "value": -1}).json()["detail"]
        assert c.put("/api/attributes/weight/values", json={"images": [other["id"]], "value": 2}).status_code == 200
        assert c.get("/api/images", params={"weight": ["2.0"]}).json()["total"] == 1  # numbers as numbers
        assert c.get("/api/images", params={"weight_ranges": "1-3"}).json()["total"] == 1  # and ranges of them
        assert c.put("/api/attributes/age/values", json={"images": [other["id"]], "value": 2}).status_code == 200
        assert c.put("/api/attributes/age/values", json={"images": [other["id"]], "value": 0}).status_code == 200  # 0: no rating
        # values a job carries are cleaned as given by hand: what cannot be is left out
        from app.attributes import creation
        assert creation.clean({"style": "cubist", "age": 99, "weight": "abc", "tags": "a, b"}) == {"tags": ["a", "b"]}
        assert creation.clean({"style": "anime", "age": 2}) == {"style": "anime", "age": 2}  # a job may carry both (given to it in the queue)
        assert [a.id for a in creation.creatable() if a.id in ("style", "age")] == ["style"]  # New task offers what goes on the prompt
        # a definition changed: renamed, a choice added; its values stay
        assert c.patch("/api/attributes/style", json={"label": "Look", "choices": ["anime", "photo", "ink"]}).status_code == 200
        assert c.put("/api/attributes/style/values", json={"images": [other["id"]], "value": "ink"}).status_code == 200
        assert c.patch("/api/attributes/style", json={"label": "Look", "choices": ["anime", "photo"]}).status_code == 200
        assert c.put("/api/attributes/style/values", json={"images": [other["id"]], "value": "photo"}).status_code == 200
        same = sum(i["prompt_hash"] == one["prompt_hash"] for i in items)
        anime = c.get("/api/images", params={"style": ["anime"], "limit": 1000}).json()
        assert anime["total"] == same and all(i["attrs"]["style"] == {"value": "anime", "own": False} for i in anime["items"])
        assert c.get("/api/images", params={"style": ["photo"]}).json()["total"] == 1
        vals = {o["value"]: o["count"] for o in c.get("/api/facets").json()["values"]["style"]["items"]}
        assert vals.pop("(none)") > 0 and vals == {"anime": same, "photo": 1}  # and the images without one
        assert c.get("/api/facets/style", params={"q": "pho"}).json()["total"] == 1
        nav = {p["hash"]: p["span"] for p in c.get("/api/prompt-nav", params={"axis": "style"}).json()}  # an axis to compare by
        assert nav[one["prompt_hash"]] == 1 and nav[other["prompt_hash"]] == 2  # its own value beside its prompt's none
        # where this user shows it: theirs, over the definition's
        assert c.put("/api/attributes/style/show", json={"sidebar": None, "menu": 5, "create": True}).status_code == 200
        shown = next(a for a in c.get("/api/attributes").json()["attributes"] if a["id"] == "style")["show"]
        assert shown["sidebar"] is None and shown["menu"] == shown["order"] and shown["create"] and shown["panel"]  # on the prompt: can be given at creation
        aged = next(a for a in c.get("/api/attributes").json()["attributes"] if a["id"] == "age")["show"]
        assert c.put("/api/attributes/age/show", json={"sidebar": 1, "create": True}).status_code == 200
        assert not next(a for a in c.get("/api/attributes").json()["attributes"] if a["id"] == "age")["show"]["create"] and not aged["create"]  # an image's own: never
        # one order, wherever attributes are listed: the user's
        ids = [a["id"] for a in c.get("/api/attributes").json()["attributes"]]
        assert c.put("/api/attributes/order", json={"ids": ["style", *[i for i in ids if i != "style"]]}).status_code == 200
        again = c.get("/api/attributes").json()["attributes"]
        assert again[0]["id"] == "style" and [a["show"]["order"] for a in again] == sorted(a["show"]["order"] for a in again)
        assert next(a for a in again if a["id"] == "style")["show"]["sidebar"] is None  # moved, still not a filter
        # a module off: its attributes leave (a required one stays)
        assert c.put("/api/attributes/modules/core_stars", json={"enabled": False}).status_code == 200
        assert "stars" not in {a["id"] for a in c.get("/api/attributes").json()["attributes"]} and "stars" not in c.get("/api/facets").json()["values"]
        assert c.put("/api/attributes/modules/core_stars", json={"enabled": True}).status_code == 200 and attributes.get("stars")
        rated = sum(o["count"] for o in c.get("/api/facets", params={"starsby": "me"}).json()["values"]["stars"]["items"] if o["value"])
        assert c.post("/api/images/rate", json={"ids": [one["id"]], "stars": 4}).json()["rated"] == 1  # counted again, at once
        after = sum(o["count"] for o in c.get("/api/facets", params={"starsby": "me"}).json()["values"]["stars"]["items"] if o["value"])
        assert after == rated + (0 if one["stars"] else 1)
        c.post("/api/images/rate", json={"ids": [one["id"]], "stars": one["stars"]})
        assert c.put("/api/attributes/modules/core_labels", json={"enabled": False}).status_code == 400
        # a single attribute off for everyone, its module on: it leaves the filters and the listing, its values stay
        assert c.put("/api/attributes/style/enabled", json={"enabled": False}).status_code == 200
        o = c.get("/api/attributes").json()
        assert "style" not in {a["id"] for a in o["attributes"]} and "style" not in c.get("/api/facets").json()["values"]
        listed = {a["id"]: (a["enabled"], a["required"]) for a in next(m for m in o["modules"] if m["id"] == "custom")["attributes"]}
        assert listed["style"] == (False, False) and listed["age"] == (True, False)  # Settings still lists it, off
        assert c.get("/api/images", params={"style": ["photo"]}).json()["total"] == c.get("/api/images").json()["total"]  # no filter by it now
        assert c.put("/api/attributes/style/enabled", json={"enabled": True}).status_code == 200
        assert c.get("/api/images", params={"style": ["photo"]}).json()["total"] == 1  # back, with its values
        assert c.put("/api/attributes/collection/enabled", json={"enabled": False}).status_code == 400  # the app needs it
        assert c.put("/api/attributes/nope/enabled", json={"enabled": False}).status_code == 404
        # gone, with its values
        for id in ("style", "age", "weight"):
            assert c.delete(f"/api/attributes/{id}").status_code == 200
        assert c.delete("/api/attributes/tags").status_code == 404  # a module's, not one's own
        assert db.connect().execute("SELECT COUNT(*) FROM attribute_values WHERE attr IN ('style', 'age', 'weight')").fetchone()[0] == 0
        assert "style" not in c.get("/api/facets").json()["values"]


def _module_zip(name: str, inside: bool = False) -> bytes:
    """An example extension (examples/extensions/<name>) as a .zip, at the top or in one folder."""
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for f in (Path(__file__).parent.parent / "examples" / "extensions" / name).iterdir():
            z.write(f, f"{name}/{f.name}" if inside else f.name)
    return buf.getvalue()


def test_extensions_installed_by_root():
    """An extension from a .zip: its attributes filter and are given like the app's own; a new type with its page code;
    a bad .zip says why; removed, its attributes leave (their values stay)."""
    import app.web as web
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan"); _wait(c)
        post = lambda data: c.post("/api/extensions/install", content=data, headers={"content-type": "application/zip"})
        assert post(_module_zip("portrait")).json() == {"id": "portrait"}
        assert post(_module_zip("palette", inside=True)).json() == {"id": "palette"}
        assert post(b"nope").status_code == 400 and "zip" in post(b"nope").json()["detail"]
        # a page of another site cannot install one, nor send one as plain text
        evil = c.post("/api/extensions/install", content=_module_zip("portrait"), headers={"content-type": "text/plain", "origin": "https://evil.example"})
        assert evil.status_code == 403
        # nor by pointing its own name at this machine (DNS rebinding): root's no-password sign-in is not given there
        rebound = {"host": "evil.example:8865", "x-forwarded-host": "evil.example:8865", "origin": "http://evil.example:8865", "sec-fetch-site": "same-origin"}
        assert c.post("/api/extensions/install", content=_module_zip("portrait"), headers={**rebound, "content-type": "application/zip"}).status_code == 403
        assert c.get("/api/users", headers=rebound).status_code == 403
        # another site cannot read either; ComfyUI's page (this machine, another port) can, to take what is dragged onto it
        assert "access-control-allow-origin" not in c.get("/api/images", headers={"origin": "https://evil.example"}).headers
        assert c.get("/api/images", headers={"origin": "http://testserver:8188"}).headers["access-control-allow-origin"] == "http://testserver:8188"
        assert c.post("/api/extensions/install", content=_module_zip("portrait"), headers={"content-type": "text/plain"}).status_code == 415
        o = c.get("/api/attributes").json()
        theirs = lambda: {e["id"]: e for e in c.get("/api/extensions").json()}  # noqa: E731
        mods = theirs()
        assert not mods["portrait"]["shipped"] and mods["portrait"]["version"] == "1.0" and mods["portrait"]["page"] is None
        assert next(m for m in o["modules"] if m["id"] == "portrait")["extension"]  # its attributes are listed, each to switch on its own
        assert mods["palette"]["page"].startswith("/api/extensions/palette/page.js?v=") and "colour" in {t["id"] for t in o["types"]}
        assert "export const ui" in c.get(mods["palette"]["page"]).text
        one = c.get("/api/images", params={"limit": 1}).json()["items"][0]
        assert c.put("/api/attributes/age/values", json={"images": [one["id"]], "value": "old"}).status_code == 200
        # a value the module works out for a new image (its compute hook): from the prompt, when it says
        from app import users as users_mod
        from app.attributes import creation, storage
        sha = db.connect().execute("SELECT sha256 FROM images WHERE id = ?", (one["id"],)).fetchone()[0]
        creation.computed(db.connect(), sha, None, users_mod.ROOT_PROFILE, {"positive": "portrait of an old woman, rim light"})
        assert storage.image_values(db.connect(), "sex", users_mod.ROOT_PROFILE, sha) == ["female"]
        creation.computed(db.connect(), sha, None, users_mod.ROOT_PROFILE, {"positive": "a man"})  # it has one now: kept
        db.connect().commit()  # as the scanner does after each image
        assert storage.image_values(db.connect(), "sex", users_mod.ROOT_PROFILE, sha) == ["female"]
        assert c.put("/api/attributes/colour/values", json={"images": [one["id"]], "value": "red"}).status_code == 400  # its module's own check
        assert c.put("/api/attributes/colour/values", json={"images": [one["id"]], "value": "#AA3300"}).status_code == 200
        got = c.get("/api/images", params={"age": ["old"], "colour": ["#aa3300"]}).json()
        assert got["total"] == 1 and got["items"][0]["attrs"]["colour"]["value"] == "#aa3300"
        assert c.put("/api/extensions/portrait", json={"enabled": False}).status_code == 200  # off: gone from the app, values kept
        assert "age" not in c.get("/api/facets").json()["values"] and c.get("/api/attributes").json()["modules"][-1]
        took = c.post("/api/attributes", json={"label": "Age", "type": "text"}).json()["id"]  # its id is still its module's
        assert took != "age" and c.delete(f"/api/attributes/{took}").status_code == 200
        assert c.put("/api/extensions/portrait", json={"enabled": True}).status_code == 200
        assert c.get("/api/images", params={"age": ["old"]}).json()["total"] == 1
        # a version whose code fails does not replace the one that works
        import io, zipfile
        bad = io.BytesIO()
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("manifest.json", '{"id": "portrait", "label": "Portraits", "version": "2.0"}')
            z.writestr("server.py", "raise RuntimeError('broken')")
        assert "broken" in post(bad.getvalue()).json()["detail"]
        assert theirs()["portrait"]["version"] == "1.0"
        for m in ("portrait", "palette"):
            assert c.delete(f"/api/extensions/{m}").status_code == 200
        assert c.delete("/api/extensions/trim").status_code == 404  # one that ships: off at most
        assert {"age", "colour"}.isdisjoint(a["id"] for a in c.get("/api/attributes").json()["attributes"])
        db.connect().execute("DELETE FROM attribute_values WHERE attr IN ('age', 'sex', 'colour')"); db.connect().commit()


def test_notifications(monkeypatch):
    """Devices turn notifications on; a job, the queue running empty and a download tell those who want to know,
    in the job's space only; a device the push service forgot is dropped; root can turn them all off."""
    import base64
    import app.web as web
    import pywebpush
    from app import jobqueue, notify, users as U

    got: list = []

    class Gone:
        status_code = 410

    def fake(info, data, **kw):
        got.append((info["endpoint"].rsplit("/", 1)[-1], json.loads(data)))
        if info["endpoint"].endswith("/gone"):
            raise pywebpush.WebPushException("gone", response=Gone())
    monkeypatch.setattr(pywebpush, "webpush", fake)

    def arrived(n):
        for _ in range(PATIENT):
            if len(got) >= n:
                time.sleep(0.05)
                return
            time.sleep(0.02)

    def queued(profile, state="waiting"):
        pid = f"n-{time.time_ns()}"
        con.execute("INSERT INTO queue (id, position, state, graph, created_at, profile) VALUES (?, 0, ?, '{}', ?, ?)", (pid, state, time.time(), profile))
        return pid

    def ends(pid, state="done"):
        jobqueue._finish(con, pid, state, None if state == "done" else "Out of memory\nmore")
        con.commit()

    def job(profile, state="done"):
        ends(queued(profile, "running"), state)

    with TestClient(web.app) as c:
        con = db.connect()
        con.execute("UPDATE queue SET state = 'cancelled' WHERE state IN ('waiting', 'running')"); con.commit()
        s = c.get("/api/notify").json()
        assert len(base64.urlsafe_b64decode(s["key"] + "==")) == 65 and s["allowed"]
        assert {e["id"]: e["on"] for e in s["events"]} == {"job_done": False, "queue_done": True, "job_failed": True, "queue_held": True, "download_done": True, "engine_stopped": True,
                                                          "archive_problem": True, "output_problem": True}
        keys = {"p256dh": "k", "auth": "a"}
        assert c.post("/api/notify/devices", json={"endpoint": "http://fcm.googleapis.com/x", "keys": keys}).status_code == 400
        assert c.post("/api/notify/devices", json={"endpoint": "https://push.example/x", "keys": keys}).status_code == 400  # not a browser's push service
        assert c.post("/api/notify/devices", json={"endpoint": "https://fcm.googleapis.com/root", "keys": keys, "name": "Chrome on Linux"}).status_code == 200
        assert c.put("/api/notify/events/job_done", json={"on": True}).status_code == 200
        assert c.put("/api/notify/events/nope", json={"on": True}).status_code == 404
        alice, _ = U.create_user(con, "notify-alice")
        notify.add_device(con, alice["id"], "https://fcm.googleapis.com/alice", "k", "a", "phone")
        notify.add_device(con, alice["id"], "https://fcm.googleapis.com/gone", "k", "a", "old phone")
        notify.choose(con, alice["id"], "job_done", True)

        job(U.ROOT_PROFILE)  # root's space: root hears, alice does not
        arrived(1)
        assert [(d, m["event"], m["title"]) for d, m in got] == [("root", "job_done", "Job done")]
        assert got[0][1]["tag"] == "jobs-done" and got[0][1]["many"] == "{n} jobs done"  # one notification counts them all
        got.clear()
        job(U.own_profile(con, alice)["id"], "failed")  # alice's: alice's two devices; the gone one is dropped
        arrived(2)
        assert sorted(d for d, _ in got) == ["alice", "gone"] and all(m["event"] == "job_failed" and "Out of memory" in m["body"] and "more" not in m["body"] for _, m in got)
        assert [d["name"] for d in notify.devices(con, alice["id"])] == ["phone"]
        got.clear()
        assert c.put("/api/notify/events/job_done", json={"on": False}).status_code == 200
        one, two = queued(U.ROOT_PROFILE, "running"), queued(U.ROOT_PROFILE)
        ends(one)
        time.sleep(0.1)
        assert got == []  # one still waits
        ends(two)  # two in one run: the queue ran empty
        arrived(1)
        assert [(d, m["event"], m["body"]) for d, m in got] == [("root", "queue_done", "2 jobs done.")]
        got.clear()
        notify.download_ended(alice["id"], "model.safetensors", "done", None)
        arrived(1)
        assert [(d, m["body"]) for d, m in got] == [("alice", "model.safetensors")]
        got.clear()
        assert c.post("/api/notify/test").json() == {"devices": 1}
        arrived(1)
        assert got[0][1]["event"] == "test"
        got.clear()
        prefs.put("notify.push.on", False)  # root's switch: nothing goes out
        job(U.ROOT_PROFILE)
        assert notify.test(con, alice["id"]) == 0 and c.post("/api/notify/devices", json={"endpoint": "https://fcm.googleapis.com/b", "keys": keys}).status_code == 403
        time.sleep(0.2)
        assert got == []
        prefs.put("notify.push.on", True)
        root_dev = c.get("/api/notify").json()["devices"][0]
        assert root_dev["name"] == "Chrome on Linux" and root_dev["last_ok"]
        assert c.delete(f"/api/notify/devices/{root_dev['id']}").status_code == 200 and c.get("/api/notify").json()["devices"] == []


def test_engine_stopping_is_told_once():
    from app.notify import EngineWatch
    w = EngineWatch()
    assert not w.check(False, False)  # never answered (starting): nothing
    assert [w.check(a, p) for a, p in ((True, False), (False, False), (False, False), (False, False), (False, False))] == [False, False, False, True, False]
    assert [w.check(a, p) for a, p in ((True, False), (False, True), (False, True), (False, True), (False, False))] == [False] * 5  # a planned stop


def test_a_push_is_encrypted_for_the_device_and_signed_by_this_install():
    """What a push service receives: the message encrypted for that device alone (it decrypts with its own key) and
    a signature it checks against this install's public key."""
    import base64
    import http.server
    import threading
    import http_ece
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from app import notify

    b64 = lambda b: base64.urlsafe_b64encode(b).decode().rstrip("=")  # noqa: E731
    unb64 = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))  # noqa: E731
    browser, secret = ec.generate_private_key(ec.SECP256R1()), os.urandom(16)
    pub = browser.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    got = {}

    class PushService(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            got["headers"], got["body"] = {k.lower(): v for k, v in self.headers.items()}, self.rfile.read(int(self.headers["content-length"]))
            self.send_response(201); self.end_headers()

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), PushService)
    threading.Thread(target=srv.handle_request, daemon=True).start()
    with TestClient(__import__("app.web", fromlist=["app"]).app):
        notify._send({"id": 0, "endpoint": f"http://127.0.0.1:{srv.server_port}/push/abc", "p256dh": b64(pub), "auth": b64(secret),
                      "site": "comfyshelf.tail1a2b.ts.net"},
                     {"title": "Job done", "body": "a red fox"})
    plain = http_ece.decrypt(got["body"], private_key=browser, auth_secret=secret, version="aes128gcm")
    assert json.loads(plain) == {"title": "Job done", "body": "a red fox"}
    auth = got["headers"]["authorization"]  # vapid t=<JWT>, k=<this install's public key>
    token, key = auth.split("t=")[1].split(",")[0], auth.split("k=")[1]
    assert key == notify.public_key()
    head, claims, sig = token.split(".")
    assert json.loads(unb64(claims))["aud"] == f"http://127.0.0.1:{srv.server_port}" and json.loads(unb64(claims))["sub"] == "https://comfyshelf.tail1a2b.ts.net"
    assert notify.sender("localhost:8865") == "https://localhost" and notify.sender("192.168.1.5:8865") == "https://192.168.1.5" and notify.sender("") == "https://localhost"
    signer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unb64(key))
    raw = unb64(sig)
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
    signer.verify(encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")), f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))


def test_every_route_says_who_may_call_it():
    """app/may.py: a route that names no one (anyone, member or root), itself or through its router, fails here."""
    import app.web as web
    from app import may
    from fastapi.routing import APIRoute
    silent = [f"{sorted(r.methods)} {r.path}" for r in web.app.routes if isinstance(r, APIRoute) and r.path.startswith("/api/") and may.of(r) is None]
    assert not silent, silent
    level = {(m, r.path): may.of(r) for r in web.app.routes if isinstance(r, APIRoute) for m in r.methods}
    assert level[("POST", "/api/manager/apply")] == "root" and level[("PUT", "/api/workflows/shelve")] == "root"
    assert level[("PUT", "/api/aliases")] == "member" and level[("GET", "/api/images")] == "anyone"
    assert all(v == "root" for (m, p), v in level.items() if p.startswith("/api/manager/") and (m, p) not in
               {("GET", "/api/manager/downloads"), ("GET", "/api/manager/import/offer")})


def test_wrong_passwords_wait_and_keys_stay_with_their_site(monkeypatch):
    from app import manager, sources, users
    a = users.Attempts()
    for _ in range(5):
        assert a.wait("name:x", "ip:1") == 0
        a.failed("name:x", "ip:1")
    assert 0 < a.wait("name:x") <= 30 and a.wait("ip:1") and a.wait("name:other", "ip:2") == 0
    a.failed("name:x")
    assert 30 < a.wait("name:x") <= 60  # longer each time
    a.ok("name:x")
    assert a.wait("name:x") == 0
    # an address made to look like a site's is not that site: no key goes with it, and it is not one of the Explorer's
    from app import explore
    monkeypatch.setattr(prefs, "get", lambda path: "KEY" if path.startswith("comfy.tokens.") else None)
    assert sources.token_for("https://civitai.com/api/download/models/1") == "KEY"
    for url in ("https://evil.example?.civitai.com/x", "https://evil.example/#.civitai.com/x", "https://notcivitai.com/x", "http://civitai.com/x",
                "https://civitai.com.evil.example/x", "https://evil.example\\@civitai.com.evil.example/"):
        assert sources.token_for(url) == "" and not explore.may_fetch(url, True), url
    # and a redirect to another site goes without it
    import urllib.request
    req = urllib.request.Request("https://civitai.com/api/download/models/1", headers={"Authorization": "Bearer KEY", "User-Agent": "x"})
    h = manager._KeyStaysHome()
    away = h.redirect_request(req, None, 302, "Found", {}, "https://files.example/abc")
    same = h.redirect_request(req, None, 302, "Found", {}, "https://civitai.com/other")
    assert "Authorization" not in away.headers and same.headers.get("Authorization") == "Bearer KEY"


def test_delete_for_good_skips_the_trash_with_the_same_checks():
    """for_good: the files are gone and nothing is left in the trash. A file that is not the one the page showed is
    kept, as for the trash. An image in the trash already is deleted too, from where it is."""
    import app.web as web
    with TestClient(web.app) as c:
        items = c.get("/api/images", params={"limit": 4, "sort": "old"}).json()["items"]
        before, paths = c.get("/api/images").json()["total"], [Path(c.get(f"/api/images/{i['id']}").json()["full_path"]) for i in items]
        shown = [{"id": i["id"], "v": i["v"]} for i in items]
        in_trash = c.get("/api/images", params={"meta": "trash"}).json()["total"]
        assert c.post("/api/images/delete", json={"items": shown[:1]}).json()["trashed"] == 1  # one is in the trash already
        stale = {"id": items[3]["id"], "v": "000000000000"}
        r = c.post("/api/images/delete", json={"items": shown[:3] + [stale], "for_good": True}).json()
        assert r["destroyed"] == 3 and r["trashed"] == 2 and r["changed"] == 1
        assert not any(p.exists() for p in paths[:3]) and paths[3].exists()
        assert c.get("/api/images").json()["total"] == before - 3
        assert c.get("/api/images", params={"meta": "trash"}).json()["total"] == in_trash  # none of them is kept there
        assert c.get(f"/api/images/{items[0]['id']}").status_code == 404


def test_an_image_deleted_for_good_leaves_nothing_behind():
    """listeners/purge.py: its thumbnail, scores, stars and notes go with it."""
    import app.web as web
    from app import context, events, thumbs
    with TestClient(web.app) as c:
        it = c.get("/api/images", params={"limit": 1, "sort": "old"}).json()["items"][0]
        d = db.connect()
        sha = d.execute("SELECT sha256 FROM images WHERE id = ?", (it["id"],)).fetchone()[0]
        assert c.get(f"/thumb/{it['id']}").status_code == 200 and thumbs.path_of(context.settings.thumb_dir, sha).exists()
        c.post("/api/images/rate", json={"ids": [it["id"]], "stars": 5})
        d.execute("INSERT OR REPLACE INTO scores (sha256, model, aesthetic) VALUES (?, 'm', 5.0)", (sha,))
        d.execute("INSERT OR REPLACE INTO auto (image_id, state) VALUES (?, 'passed')", (it["id"],))
        d.commit()
        assert c.post("/api/images/delete", json={"items": [{"id": it["id"], "v": it["v"]}]}).json()["trashed"] == 1
        assert c.post("/api/images/destroy", json={"ids": [it["id"]]}).json()["destroyed"] == 1
        events.drain()
        left = lambda sql, *a: db.connect().execute(sql, a).fetchone()  # noqa: E731
        assert not left("SELECT 1 FROM scores WHERE sha256 = ?", sha) and not left("SELECT 1 FROM auto WHERE image_id = ?", it["id"])
        assert not left("SELECT 1 FROM attribute_values WHERE kind = 'image' AND target = ?", sha)
        assert not thumbs.path_of(context.settings.thumb_dir, sha).exists()


def test_a_lighter_picture_for_a_phone():
    import app.web as web
    with TestClient(web.app) as c:
        it = c.get("/api/images", params={"limit": 1}).json()["items"][0]
        r = c.get(it["file"].replace("/file/", "/preview/"))
        assert r.status_code == 200 and r.headers["content-type"] == "image/webp" and "immutable" in r.headers["cache-control"]
        assert c.get("/preview/99999999").status_code == 404


def test_dimensions_and_lora_strength_narrow_the_gallery():
    """Dimensions filter like any counted value (the sidebar lists the most used). LoRA strength takes values and
    ranges of decimal numbers. Together they leave only the images of that size with a LoRA at that strength."""
    import app.web as web
    with TestClient(web.app) as c:
        items = c.get("/api/images", params={"limit": 200, "meta": "with"}).json()["items"]
        dims = {}
        for i in items:
            w, h = i["made_size"] or (i["width"], i["height"])  # the size it was generated at (an enhanced image: its original's)
            dims.setdefault(f"{w}x{h}", []).append(i)
        f = c.get("/api/facets").json()["values"]["dims"]
        assert {str(o["value"]): o["count"] for o in f["items"]} == {k: len(v) for k, v in dims.items()} and f["total"] == len(dims)
        size, those = max(dims.items(), key=lambda kv: len(kv[1]))
        got = c.get("/api/images", params={"dims": [size], "limit": 200, "meta": "with"}).json()
        assert got["total"] == len(those) and {i["id"] for i in got["items"]} == {i["id"] for i in those}
        # strengths: one value, a range, several; an image counts when any of its LoRAs is in one of them
        strengths = sorted({l["strength"] for i in items for l in i["loras"] if l["strength"] is not None})
        assert strengths, "the demo library has LoRAs"
        s = strengths[0]
        with_s = {i["id"] for i in items if any(l["strength"] == s for l in i["loras"])}
        ids = lambda **p: {i["id"] for i in c.get("/api/images", params={"limit": 200, "meta": "with", **p}).json()["items"]}
        assert ids(lstr=f"{s:g}") == with_s
        assert ids(lstr=f"0-{strengths[-1]:g}") == {i["id"] for i in items if i["loras"]}
        assert ids(lstr="50..60") == set()
        assert ids(lstr=f"{s:g}", dims=[size]) == with_s & {i["id"] for i in those}
        assert c.get("/api/images", params={"lstr": "strong"}).status_code == 400
        # by dimensions: fewer pixels first, and at the same number of pixels by width, so each size is one run
        size = lambda i: i["made_size"] or (i["width"], i["height"])  # noqa: E731
        by = [(size(i)[0] * size(i)[1], size(i)[0]) for i in c.get("/api/images", params={"limit": 200, "meta": "with", "sort": "dims", "desc": False}).json()["items"]]
        assert by == sorted(by)
        a = {x["id"]: x for x in c.get("/api/attributes").json()["attributes"]}
        assert a["dims"]["filter"] and a["lora_strength"]["filter"] and a["lora_strength"]["params"][0]["name"] == "lstr"


def test_new_scores_reach_the_pages_of_the_images_space():
    """The scorer writes in its own process: the server notices new scores and says which images changed, so an
    open gallery shows the predicted stars without being reloaded."""
    from app import events
    from app.background import scored
    import app.web as web
    with TestClient(web.app):
        heard: list = []
        listen = events.on("image.changed")(lambda e: heard.append(e))
        try:
            prefs.put("gallery.scores.on", True)
            scored._since["at"] = None
            scored._tell()  # the first look: from now on
            con = db.connect()
            img = con.execute("SELECT id, sha256, profile FROM images WHERE missing = 0 LIMIT 1").fetchone()
            con.execute("DELETE FROM scores WHERE sha256 = ?", (img["sha256"],))
            con.execute("INSERT INTO scores (sha256, model, aesthetic, match, emb, at) VALUES (?, 'x', 6.0, NULL, NULL, ?)", (img["sha256"], time.time() + 1))
            con.commit()
            scored._tell()
            events.drain()
            said = [e for e in heard if e.data.get("what") == "stars"]
            assert said and img["id"] in said[0].data["ids"] and said[0].profile == img["profile"]
            heard.clear(); scored._tell(); events.drain()
            assert not heard  # said once
        finally:
            events._listeners["image.changed"].remove(listen)
            prefs.put("gallery.scores.on", False)
            db.connect().execute("DELETE FROM scores WHERE model = 'x'"); db.connect().commit()


def test_the_gallery_sorts_by_any_attribute_that_can_in_both_directions():
    """Each attribute that sorts gives an order, rising and falling. Text is in natural order, numbers by value, and
    images without a value come last either way. "new" and "old" still mean the generated time."""
    from app.db import natkey
    import app.web as web
    with TestClient(web.app) as c:
        attrs = {a["id"]: a for a in c.get("/api/attributes").json()["attributes"]}
        # the Sort list: what each attribute says of itself (its place, its heading); others can still be sorted by in the address
        listed = sorted((a["show"]["sort"], a["show"]["sort_group"] or "", a["label"]) for a in attrs.values() if a["sorts"])
        assert [x[2] for x in listed if not x[1]] == ["Generated", "Dimensions", "Name", "Collection", "Prompt", "Model", "LoRA"]
        assert [x[2] for x in listed if x[1] == "Sampling"] == ["CFG", "Denoise", "Sampler", "Scheduler", "Seed", "Steps"]
        assert not any(attrs[k]["sorts"] for k in ("stars", "tags", "lora_strength", "checked", "flaws", "enhanced"))
        page = lambda **p: c.get("/api/images", params={"limit": 200, "meta": "with", **p}).json()["items"]
        text = {r["id"]: r["positive"] for r in db.connect().execute("SELECT id, positive FROM images")}  # a prompt sorts by its text
        made = [i["id"] for i in page(sort="made")]
        assert made == [i["id"] for i in page(sort="new")] == [i["id"] for i in page(sort="made", desc=True)]
        assert [i["id"] for i in page(sort="old")] == [i["id"] for i in page(sort="made", desc=False)]
        for key, value in (("seed", lambda i: i["seed"]), ("steps", lambda i: i["steps"]), ("cfg", lambda i: i["cfg"]),
                           ("dims", lambda i: (i["made_size"] or (i["width"], i["height"]))[0] * (i["made_size"] or (i["width"], i["height"]))[1]), ("sampler", lambda i: natkey(i["sampler"])),
                           ("prompt", lambda i: natkey(text[i["id"]]))):
            for desc in (False, True):
                got = [value(i) for i in page(sort=key, desc=desc)]
                assert got == sorted(got, reverse=desc), (key, desc)
        # several values: the edge the order starts from (rising: the lowest, falling: the highest); none: last
        for desc in (False, True):
            got = [i["loras"] for i in page(sort="lora_strength", desc=desc)]
            edge = [(max if desc else min)(l["strength"] for l in ls) if ls else None for ls in got]
            have = [e for e in edge if e is not None]
            assert have == sorted(have, reverse=desc) and edge[len(have):] == [None] * (len(edge) - len(have))
        assert c.get("/api/images", params={"sort": "nothing"}).status_code == 200  # an unknown one: the newest first


def test_rows_take_their_place_from_their_edge_image_and_pages_hold_whole_rows():
    """In rows (a grouped Grid, the Matrix's rows) a row's place comes from the image at the edge its order starts
    from, and a page takes whole rows until it has both minimums."""
    import app.web as web
    with TestClient(web.app) as c:
        everything = c.get("/api/images", params={"limit": 200, "meta": "with"}).json()["items"]
        made = {r["id"]: r["made_at"] for r in db.connect().execute("SELECT id, made_at FROM images")}
        by = {}
        for i in everything:
            by.setdefault(i["prompt_hash"], []).append(i)
        # one big page: every row, in order of each row's newest image (descending), then oldest (ascending)
        for desc, edge in ((True, max), (False, min)):
            got = c.get("/api/images", params={"rows": "prompt", "min_rows": 1000, "min_images": 1, "sort": "made", "desc": desc, "meta": "with"}).json()
            assert got["pages"] == 1 and got["total"] == len(everything) and len(got["items"]) == len(everything)
            order = list(dict.fromkeys(i["prompt_hash"] for i in got["items"]))
            assert len(order) == len(by)
            places = [edge(made[x["id"]] for x in by[h]) for h in order]
            assert places == sorted(places, reverse=desc)
            assert [i["row"] for i in got["items"]] == sorted(i["row"] for i in got["items"])  # a row's images side by side
        # whole rows per page, until both minimums are met
        seen, pages, p = [], None, 0
        while pages is None or p < pages:
            got = c.get("/api/images", params={"rows": "prompt", "page": p, "min_rows": 2, "min_images": 3, "meta": "with"}).json()
            pages = got["pages"]
            hashes = list(dict.fromkeys(i["prompt_hash"] for i in got["items"]))
            assert all(len([i for i in got["items"] if i["prompt_hash"] == h]) == len(by[h]) for h in hashes)  # never half a row
            if p < pages - 1:
                assert len(hashes) >= 2 and len(got["items"]) >= 3
            seen += hashes
            p += 1
        assert sorted(seen) == sorted(by) and len(seen) == len(set(seen))  # every row once
        assert c.get("/api/images", params={"rows": "prompt", "page": 999, "min_rows": 2, "min_images": 3, "meta": "with"}).json()["page"] == pages - 1  # past the end: the last
        assert c.get("/api/images", params={"rows": "nothing"}).status_code == 400


def test_similar_prompts_share_a_row_and_exact_ones_stay_apart_elsewhere():
    """With "Similar prompts" set, prompts a few characters apart are one row where the gallery arranges by prompt,
    named after the oldest; the cards keep their own prompt, and with the setting at 0 every prompt is its own row."""
    import app.web as web
    from app import similar
    from tests.samples import graph, write_png
    assert similar.clusters({"a": "one two three", "b": "one two three.", "c": "one two, three.", "d": "something else"}, 1) == [["a", "b", "c"]]  # a chain: a-b, b-c
    assert similar.clusters({"a": "cat", "b": "bat"}, 1) == [["a", "b"]] and similar.clusters({"a": "cat", "b": "dog"}, 2) == []
    with TestClient(web.app) as c:
        if c.get("/api/facets").json()["counts"]["total"] == 0:
            make_demo(TMP / "images")
        scene = "standing on a pier at dusk, long exposure, 35mm photo"
        for i, s in enumerate((scene, scene + ".", scene.replace("dusk", "dusk,"))):
            write_png(TMP / "images" / "near" / f"n{i}.png", graph(seed=31000 + i, scene=s))
        c.post("/api/jobs/scan"); _wait(c)
        rows = {"rows": "prompt", "min_rows": 1000, "min_images": 1, "meta": "with", "seed": [31000, 31001, 31002]}
        apart = c.get("/api/images", params=rows).json()["items"]
        assert len({i["row"] for i in apart}) == 3 and all(i["prompt_group"] is None for i in apart)
        try:
            assert c.put("/api/prefs", json={"key": "gallery.prompts.similar", "value": 2}).json()["value"] == 2
            near = c.get("/api/images", params=rows).json()["items"]
            assert len({i["row"] for i in near}) == 1 and len({i["prompt_hash"] for i in near}) == 3
            group = {(i["prompt_group"]["hash"], i["prompt_group"]["prompts"]) for i in near}
            assert len(group) == 1 and next(iter(group))[1] == 3 and next(iter(group))[0] in {i["prompt_hash"] for i in near}
            c.put("/api/prefs", json={"key": "gallery.prompts.similar", "value": 0})  # off again: apart at once
            assert len({i["row"] for i in c.get("/api/images", params=rows).json()["items"]}) == 3
            # exact prompts everywhere else: the filter by one of them finds its image alone
            c.put("/api/prefs", json={"key": "gallery.prompts.similar", "value": 2})
            assert c.get("/api/images", params={"prompt": [near[0]["prompt_hash"]], "meta": "with"}).json()["total"] == 1
        finally:
            c.put("/api/prefs", json={"key": "gallery.prompts.similar", "value": None})


def test_rows_sorted_by_one_of_their_fields_stay_together():
    """Rows by prompt and steps, sorted by prompt: a prompt's rows side by side (fewer steps first), also when the
    prompt stands for similar ones that only some of its rows have."""
    import app.web as web
    from tests.samples import graph, write_png
    scene = "zebra standing in a field"
    made = ((scene, 8, 32000), (scene + ".", 8, 32001), (scene, 10, 32002), (scene + ", at noon with low clouds", 8, 32003))
    with TestClient(web.app) as c:
        if c.get("/api/facets").json()["counts"]["total"] == 0:
            make_demo(TMP / "images")
        for i, (s, steps, seed) in enumerate(made):
            write_png(TMP / "images" / "zebra" / f"z{i}.png", graph(seed=seed, scene=s, steps=steps))
        c.post("/api/jobs/scan"); _wait(c)
        try:
            c.put("/api/prefs", json={"key": "gallery.prompts.similar", "value": 2})
            for desc in (True, False):
                items = c.get("/api/images", params={"rows": "prompt,steps", "min_rows": 1000, "min_images": 1, "meta": "with",
                                                     "sort": "prompt", "desc": desc, "seed": [m[2] for m in made]}).json()["items"]
                rows = list(dict.fromkeys(((i["prompt_group"] or {}).get("hash") or i["prompt_hash"], i["steps"]) for i in items))
                assert len(rows) == 3, rows
                prompts = [r[0] for r in rows]
                twice = next(p for p in prompts if prompts.count(p) == 2)
                at = [i for i, p in enumerate(prompts) if p == twice]
                assert at[1] == at[0] + 1, rows  # the zebra's two rows side by side
                assert [rows[i][1] for i in at] == [8, 10], rows  # fewer steps first
        finally:
            c.put("/api/prefs", json={"key": "gallery.prompts.similar", "value": None})
        # prompts that share their first 200 characters (a long preamble, then each its own scene), made in turns:
        # sorted by prompt, each one's images and rows still together
        pre = "indoors, standing by a tall window in soft morning light, " * 4
        turns = [(pre + "reading a book", 8, 33000), (pre + "drinking tea", 8, 33001), (pre + "reading a book", 10, 33002),
                 (pre + "drinking tea", 10, 33003), (pre + "reading a book", 8, 33004)]
        for i, (s, steps, seed) in enumerate(turns):
            write_png(TMP / "images" / "pre" / f"p{i}.png", graph(seed=seed, scene=s, steps=steps))
        c.post("/api/jobs/scan"); _wait(c)
        seeds = [t[2] for t in turns]
        for desc in (True, False):
            grid = c.get("/api/images", params={"sort": "prompt", "desc": desc, "meta": "with", "seed": seeds, "limit": 50}).json()["items"]
            hashes = [i["prompt_hash"] for i in grid]
            assert len(hashes) == 5 and len(list(dict.fromkeys(hashes))) == 2 and hashes == sorted(hashes, key=hashes.index), hashes
            items = c.get("/api/images", params={"rows": "prompt,steps", "min_rows": 1000, "min_images": 1, "meta": "with",
                                                 "sort": "prompt", "desc": desc, "seed": seeds}).json()["items"]
            rows = list(dict.fromkeys((i["prompt_hash"], i["steps"]) for i in items))
            assert [r[0] for r in rows] == sorted((r[0] for r in rows), key=[r[0] for r in rows].index) and [r[1] for r in rows][:2] == [8, 10], rows


def test_an_engine_that_went_away_is_asked_again_when_it_is_back():
    """What the engine offers is kept and given at once for a while (comfy.Client.get). When the monitor loses the
    engine (it stopped, or restarts with other packs), nothing kept is given again."""
    from app import comfy
    from app.monitor import Monitor
    from tests.fake_comfy import FakeComfy
    fc = FakeComfy(TMP / "images" / ".staging")
    srv, ws = fc.serve(), fc.serve_ws()
    client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}", client_id="lost-test")
    mon = Monitor(client.url, "lost-test", ws_url=f"ws://127.0.0.1:{ws.socket.getsockname()[1]}/ws", lost=client.restarting)
    mon.start()
    try:
        for _ in range(PATIENT):
            if mon.connected:
                break
            time.sleep(0.05)
        assert mon.connected and client.object_info() and "/object_info" in client._cache
        fc.sockets["lost-test"].close()  # the engine closes the connection: it is going away
        for _ in range(PATIENT):
            if "/object_info" not in client._cache:
                break
            time.sleep(0.05)
        assert "/object_info" not in client._cache
    finally:
        mon.stop(); ws.shutdown(); srv.shutdown()


def test_several_loras_picked_find_images_with_any_of_them():
    """The LoRA filter, like every other: two picked show the images that use either, "(none)" those with no LoRA."""
    import app.web as web
    with TestClient(web.app) as c:
        if c.get("/api/facets").json()["counts"]["total"] == 0:
            make_demo(TMP / "images")
            c.post("/api/jobs/scan"); _wait(c)
        total = lambda **p: c.get("/api/images", params={"limit": 1, **p}).json()["total"]  # noqa: E731
        names = sorted({lo["name"] for i in c.get("/api/images", params={"limit": 500, "meta": "with"}).json()["items"] for lo in i["loras"]})
        a, none = total(lora=[names[0]]), total(lora=["(none)"])
        assert a > 0 and none > 0
        assert total(lora=[names[0], "(none)"]) == a + none  # either, not both (which no image is)


def test_an_image_that_arrives_gets_its_thumbnail_in_the_background(monkeypatch):
    """Nothing asks for it and no scan makes it: the arrival is reacted to (listeners/thumbnails.py), and the
    thumbnails' worker makes it a moment later."""
    import app.web as web
    from app import context, thumbs
    from tests.samples import graph, write_png
    monkeypatch.setattr(thumbs, "backfill", lambda *a, **k: 0)  # not the walk after a scan: the arrival itself
    with TestClient(web.app) as c:
        write_png(TMP / "images" / "arrivals" / "a1.png", graph(seed=551177, scene="a lighthouse at dawn"))
        c.post("/api/jobs/scan"); _wait(c)
        it = c.get("/api/images", params={"seed": [551177], "meta": "with"}).json()["items"][0]
        sha = db.connect().execute("SELECT sha256 FROM images WHERE id = ?", (it["id"],)).fetchone()[0]
        small = thumbs.path_of(context.settings.thumb_dir, sha)
        for _ in range(PATIENT):
            if small.exists():
                break
            time.sleep(0.1)
        assert small.exists()


def test_similar_images_by_each_measure_the_closest_first():
    """"Similar" narrows the gallery to the images that look like one and puts the closest first. Composition and
    Same picture are worked out in the background from the thumbnails; Content reads what the scores keep."""
    import app.web as web
    import numpy as np
    from PIL import Image, ImageDraw
    from app import context, looks
    from tests.samples import graph

    def picture(name, coarse, fine, seed, speck=False):
        """A picture with a layout (large patches of colour: coarse) and detail of its own on top (fine)."""
        from PIL.PngImagePlugin import PngInfo
        big = lambda a: np.asarray(Image.fromarray(a.astype(np.uint8)).resize((448, 576), Image.Resampling.BICUBIC), dtype=np.float32)  # noqa: E731
        im = big(np.random.default_rng(coarse).integers(0, 255, (5, 4, 3))) + big(np.random.default_rng(fine).integers(-60, 60, (20, 16, 3)) + 128) - 128
        out = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))
        if speck:
            ImageDraw.Draw(out).ellipse([100, 260, 116, 276], fill=(255, 255, 255))
        info = PngInfo()
        info.add_text("prompt", json.dumps(graph(seed=seed, scene="similar pictures")))
        (TMP / "images" / "alike").mkdir(parents=True, exist_ok=True)
        out.save(TMP / "images" / "alike" / name, pnginfo=info)

    picture("a.png", 1, 1, 660001)
    picture("a-retouched.png", 1, 1, 660002, speck=True)  # the same picture, a speck added
    picture("a-warmer.png", 1, 2, 660003)                 # the same layout, other detail
    picture("b.png", 3, 3, 660004)                        # another picture
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan"); _wait(c)
        name = lambda i: i["path"].rsplit("/", 1)[-1]  # noqa: E731
        ids = {name(i): i["id"] for i in c.get("/api/images", params={"seed": [660001, 660002, 660003, 660004], "meta": "with"}).json()["items"]}
        assert len(ids) == 4
        looks.wake()  # (what the images arriving does, and then what the worker does: here now, not a moment later)
        while looks.work(context.settings.thumb_dir):
            pass
        ms = {m["id"]: m for m in c.get("/api/similar/measures").json()}
        assert list(ms) == ["content", "composition", "same"] and ms["same"]["ready"] >= 4 and ms["composition"]["ready"] >= 4
        a = ids["a.png"]

        def like(by, **more):
            r = c.get("/api/images", params={"like": a, "likeby": by, "sort": "similar", "desc": True, "limit": 50, **more})  # "similar": a way to sort that is not in the Sort list
            assert r.status_code == 200, r.text
            return [name(i) for i in r.json()["items"]]
        assert like("same", likecut=0)[:2] == ["a.png", "a-retouched.png"]  # itself, then the one a speck apart
        assert like("same", likecut=90) == ["a.png", "a-retouched.png"]     # the others are not the same picture
        assert like("composition", likecut=0)[:3] == ["a.png", "a-retouched.png", "a-warmer.png"] and like("composition", likecut=60) == ["a.png", "a-retouched.png", "a-warmer.png"]
        assert like("same") == like("same", likecut=ms["same"]["cut"])      # left out: the user's setting
        near = {n["id"]: n["count"] for n in c.get(f"/api/similar/{a}").json()}  # the side panel's numbers: the others that close
        assert near == {"content": None, "composition": len(like("composition")) - 1, "same": 1}
        # Content: what the scores keep. Nothing scored: nothing is like it; scored: by their embeddings
        assert like("content", likecut=0) == []
        shas = {n: db.connect().execute("SELECT sha256 FROM images WHERE id = ?", (i,)).fetchone()[0] for n, i in ids.items()}
        embs = {"a.png": [1, 0, 0], "a-retouched.png": [0.99, 0.1, 0], "a-warmer.png": [0.8, 0.6, 0], "b.png": [0.2, 0.1, 0.97]}
        con = db.connect()
        for n, e in embs.items():
            v = np.zeros(768, dtype=np.float16)
            v[:3] = e
            con.execute("INSERT OR REPLACE INTO scores (sha256, model, aesthetic, match, emb, at) VALUES (?, 'test', 5, NULL, ?, ?)", (shas[n], v.tobytes(), time.time()))
        con.commit()
        assert like("content", likecut=0)[:4] == ["a.png", "a-retouched.png", "a-warmer.png", "b.png"] and like("content", likecut=50) == ["a.png", "a-retouched.png", "a-warmer.png"]
        # the rest of the gallery works as ever on top of it: another filter, the counts
        assert like("same", likecut=0, seed=[660004]) == ["b.png"]
        assert c.get("/api/facets", params={"like": a, "likeby": "same", "likecut": 90}).status_code == 200
        assert c.get("/api/images", params={"like": a, "likeby": "nothing"}).status_code == 400
        con.execute("DELETE FROM scores WHERE model = 'test'")
        con.commit()


def test_the_gallery_search_ignores_case_also_of_accented_letters():
    import app.web as web
    from tests.samples import graph, write_png
    with TestClient(web.app) as c:
        write_png(TMP / "images" / "accents" / "n1.png", graph(seed=771201, scene="Niña en un Café, luz cálida"))
        c.post("/api/jobs/scan"); _wait(c)
        total = lambda q: c.get("/api/images", params={"q": q, "seed": [771201], "meta": "with"}).json()["total"]  # noqa: E731
        assert [total(q) for q in ("niña", "NIÑA", "café", "CAFÉ", "Luz Cálida", "ACCENTS/N1", "playa")] == [1, 1, 1, 1, 1, 1, 0]
        assert c.get("/api/facets/prompt", params={"q": "NIÑA EN UN CAFÉ"}).json()["total"] == 1


def test_a_file_has_a_name_that_the_search_finds_and_that_others_may_have_too():
    """A friendly name, in the place of its hash: found by any part, in any case; nothing says it must be one file's."""
    import app.web as web
    from tests.samples import graph, write_png
    with TestClient(web.app) as c:
        for i in range(3):
            write_png(TMP / "images" / "named" / f"m{i}.png", graph(seed=771300 + i, scene="A plain wall"))
        c.post("/api/jobs/scan"); _wait(c)
        get = lambda **q: c.get("/api/images", params={"seed": [771300, 771301, 771302], "meta": "with", **q}).json()["items"]  # noqa: E731
        ids = [x["id"] for x in get(sort="seed", desc=False)]
        give = lambda which, v: c.put("/api/attributes/name/values", json={"images": which, "value": v}).status_code  # noqa: E731
        assert give(ids[:2], "  La   Niña del pasillo ") == 200 and give(ids[2:], "Movie 12") == 200
        found = lambda q: sorted(x["id"] for x in get(q=q))  # noqa: E731
        assert [found(q) for q in ("la niña", "PASILLO", "movie 1", "mov", "nobody")] == [ids[:2], ids[:2], ids[2:], ids[2:], []]
        d = c.get(f"/api/images/{ids[0]}").json()
        assert d["attrs"]["name"]["value"] == "La Niña del pasillo" and found(d["sha256"][:20]) == [ids[0]]  # the hash still finds the one file
        assert [x["id"] for x in get(sort="name", desc=False)] == [*ids[:2], ids[2]] or [x["id"] for x in get(sort="name", desc=False)] == [ids[1], ids[0], ids[2]]
        assert give(ids[:1], None) == 200 and found("pasillo") == [ids[1]] and c.get(f"/api/images/{ids[0]}").json()["attrs"]["name"]["value"] is None


def test_waiting_jobs_are_read_for_the_gallery_only_when_asked():
    """A waiting job is in no page of the gallery until "Queued" is on. Then each is placed among the page's
    images by the gallery's order, and in its row when the gallery is in rows. Jobs count in pages as images do: a
    page never holds more than its size, however many jobs wait. A job's card can be rated, read again and opened
    like an image's."""
    import app.web as web
    from app import comfy, context, jobqueue
    from tests.fake_comfy import FakeComfy
    _fresh_queue()
    con = db.connect()
    jobqueue.set_paused(con, True)
    srv = FakeComfy(TMP / "images" / ".staging").serve()
    context.comfy_client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    try:
        with TestClient(web.app) as c:
            page = lambda **kw: c.get("/api/images", params={"meta": "with", **kw}).json()  # noqa: E731
            src = page(limit=1, sort="new")["items"][0]
            before = con.execute("SELECT COUNT(*) FROM images").fetchone()[0]
            r = c.post("/api/gen/submit", json={"image_id": src["id"], "seed_mode": "list", "seed_spec": "900001, 900002"}).json()
            assert r["sent"] == 2 and con.execute("SELECT COUNT(*) FROM images").fetchone()[0] == before  # nothing written for them
            plain, total = page(limit=5, sort="new"), page(limit=5, sort="new")["total"]
            assert not any(x.get("making") for x in plain["items"]) and len(plain["items"]) == 5
            first = page(limit=5, sort="new", queued="1")
            jobs = [x for x in first["items"] if x.get("making")]
            # the count is the images', the pages count the jobs too
            assert first["total"] == total and first["pages"] == -(-(total + 2) // 5) and len(first["items"]) == 5  # the two jobs, then three images
            assert [x["making"] for x in first["items"][:2]] == r["prompt_ids"][::-1] and {x["seed"] for x in jobs} == {900001, 900002}  # the newest first: ahead of every image
            assert all(x["id"] < 0 and x["thumb"] == "" and x["prompt_hash"] == src["prompt_hash"] for x in jobs)
            assert not any(x.get("making") for x in page(limit=5, offset=5, sort="new", queued="1")["items"])  # the first page's, not every page's
            old = page(limit=5, sort="old", queued="1")
            assert not any(x.get("making") for x in old["items"])  # the oldest first: the jobs are at the far end
            at = (total + 1) // 5 * 5  # the last page; with one card on it, the other job ends the page before
            last = page(limit=5, offset=max(0, at - 5), sort="old", queued="1")["items"] + page(limit=5, offset=at, sort="old", queued="1")["items"]
            assert [x.get("making") for x in last[-2:]] == r["prompt_ids"]
            by_seed = page(limit=1000, sort="seed", desc="false", queued="1")["items"]
            assert [x["seed"] for x in by_seed if x["seed"] is not None] == sorted(x["seed"] for x in by_seed if x["seed"] is not None)  # among the images, by the order
            # jobs that fall between images: seeds amid the images' own
            seeds = sorted({x["seed"] for x in page(limit=1000, sort="seed", desc="false")["items"] if x["seed"] is not None})
            assert len(seeds) >= 2
            mid = [seeds[0] + 1, seeds[0] + 2]  # after the lowest seed's images, before the next seed's
            more = c.post("/api/gen/submit", json={"image_id": src["id"], "seed_mode": "list", "seed_spec": ", ".join(map(str, mid))}).json()
            r["prompt_ids"] += more["prompt_ids"]
            total -= 2  # counted below as images plus the four jobs
            # every page, walked: each card once, in the gallery's order, never more than a page's size
            for sort_, desc_ in (("new", "true"), ("seed", "false")):
                seen, every = [], page(limit=1, sort=sort_, desc=desc_, queued="1")["pages"]  # the cards as they are now (pages of one)
                assert every >= total + 4
                for off in range(0, every, 3):
                    items = page(limit=3, offset=off, sort=sort_, desc=desc_, queued="1")["items"]
                    assert len(items) <= 3
                    seen += items
                assert len(seen) == every and len({x["id"] for x in seen}) == every, sort_
                if sort_ == "seed":
                    known = [x["seed"] for x in seen if x["seed"] is not None]
                    assert known == sorted(known)
            # in rows (by prompt): the jobs are in their prompt's row, and count in it
            rows = page(rows="prompt", sort="new", min_rows=1, min_images=1)
            with_jobs = page(rows="prompt", sort="new", min_rows=1, min_images=1, queued="1")
            assert with_jobs["pages"] == rows["pages"] and with_jobs["total"] == rows["total"]
            # each page says where it starts in the whole list, whatever its pages hold (the panel's 100/1000)
            seen_ = 0
            for k, start in enumerate(with_jobs["starts"]):
                one = page(rows="prompt", sort="new", min_rows=1, min_images=1, queued="1", page=k)
                assert one["offset"] == start == seen_
                seen_ += len(one["items"])
            assert seen_ == with_jobs["total"] + with_jobs["jobs"] and with_jobs["jobs"] == 4
            assert page(limit=5, offset=5, queued="1")["offset"] == 5 and page(limit=5, queued="1")["jobs"] == 4
            mine = [x for x in with_jobs["items"] if x.get("making")]
            if any(x["prompt_hash"] == src["prompt_hash"] for x in rows["items"]):
                assert len(mine) == 4 and {x["row"] for x in mine} == {x["row"] for x in with_jobs["items"] if x["prompt_hash"] == src["prompt_hash"] and not x.get("making")}
            # the prompt navigator counts them in when they are shown: what the prompt has to compare includes their seeds
            nav = lambda **kw: next(p for p in c.get("/api/prompt-nav", params={"meta": "with", "axis": "seed", **kw}).json() if p["hash"] == src["prompt_hash"])  # noqa: E731
            assert (nav(queued="1")["count"], nav(queued="1")["span"]) == (nav()["count"] + 4, nav()["span"] + 4)
            # jobs that have no value to compare add none (no job has been through Auto)
            styled = lambda **kw: next(p for p in c.get("/api/prompt-nav", params={"meta": "with", "axis": "auto", **kw}).json() if p["hash"] == src["prompt_hash"])["span"]  # noqa: E731
            assert styled(queued="1") == styled()
            # a filter the jobs do not meet leaves them out; one they meet keeps them
            assert not any(x.get("making") for x in page(seeds=f"{max(mid) + 1}-{max(mid) + 3}", queued="1")["items"])
            assert len([x for x in page(seeds="900001", queued="1")["items"] if x.get("making")]) == 1
            # a job's card: rated, read again, opened
            jid = jobs[0]["id"]
            assert c.post("/api/images/rate", json={"ids": [jid], "stars": 4}).json()["rated"] == 1
            still = c.post("/api/images/still", params={"meta": "with", "queued": "1"}, json={"ids": [jid]}).json()
            assert still["items"][0]["stars"] == 4 and still["out"] == []
            assert c.get(f"/api/images/{jid}").json()["seed"] == jobs[0]["seed"]
            assert c.post("/api/queue/images", json={"ids": [jobs[0]["making"]]}).json()["items"][0]["id"] == jid
            assert c.post("/api/queue/cancel", json={"ids": r["prompt_ids"]}).status_code < 300
            assert not any(x.get("making") for x in page(limit=5, sort="new", queued="1")["items"])
            # the rating goes with its job
            assert _until(lambda: not con.execute("SELECT 1 FROM attribute_values WHERE target LIKE 'job-%'").fetchone())
    finally:
        srv.shutdown()
        _fresh_queue()


def test_a_model_is_deleted_from_the_models_folder_unless_the_queue_needs_it(tmp_path, monkeypatch):
    """Library > Models, Delete: the file goes from the models folder. Refused while a job in the queue loads it, and
    for a name that points outside the folder."""
    import app.web as web
    from app import comfy, context, jobqueue
    _fresh_queue()
    models = tmp_path / "models"
    for f in ("checkpoints/sub/gone.safetensors", "loras/style.safetensors", "checkpoints/kept.safetensors"):
        (models / f).parent.mkdir(parents=True, exist_ok=True)
        (models / f).write_bytes(b"x")
    (tmp_path / "secret.txt").write_text("x")
    monkeypatch.setattr(context, "comfy_client", comfy.Client("http://127.0.0.1:9", models_dir=models))
    con = db.connect()
    jobqueue.set_paused(con, True)
    try:
        with TestClient(web.app) as c:
            rm = lambda kind, file: c.post("/api/models/delete", json={"kind": kind, "file": file})  # noqa: E731
            assert rm("model", "sub/gone.safetensors").status_code == 200 and not (models / "checkpoints/sub/gone.safetensors").exists()
            assert rm("model", "sub/gone.safetensors").status_code == 404
            assert rm("lora", "../../secret.txt").status_code == 404 and (tmp_path / "secret.txt").exists()
            assert rm("sticker", "style.safetensors").json()["detail"] == "There is no kind of model called 'sticker'."
            assert rm("lora", "style.safetensors").status_code == 200
            pid = jobqueue.add(con, {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "kept.safetensors"}}})
            r = rm("model", "kept.safetensors")
            assert r.status_code == 409 and r.json()["detail"] == "1 queued job uses this model. Cancel the job first." and (models / "checkpoints/kept.safetensors").exists()
            jobqueue.cancel(con, None, [pid])
            assert rm("model", "kept.safetensors").status_code == 200
    finally:
        _fresh_queue()


def test_a_cookie_that_is_no_session_does_not_skip_the_checks_on_root_without_a_password():
    """Root without a password is signed in by default from this machine, at its own address. A made-up cookie must
    not lift either check (another device; a site's own name, as with DNS rebinding)."""
    import app.web as web
    from app import access
    access.forget()
    with TestClient(web.app) as c:
        c.cookies.set(access.COOKIE, "x")
        assert c.get("/api/users", headers={"x-real-ip": "192.168.1.50"}).status_code == 401
        assert c.get("/api/users", headers={"host": "attacker.example:8865"}).status_code == 403
        assert c.get("/api/users").status_code == 200  # this machine, its own address: as without the cookie


def test_rows_in_a_custom_order():
    """Custom: the rows named first, in that order, then the others, the newest first. Each card says its row's id."""
    import app.web as web
    with TestClient(web.app) as c:
        get = lambda **kw: c.get("/api/images", params={"meta": "with", "rows": "prompt", "min_rows": 1000, "min_images": 1, **kw}).json()  # noqa: E731
        base = get(sort="custom")
        ids = list(dict.fromkeys(x["row_id"] for x in base["items"]))
        assert len(ids) >= 2 and all(x["row_id"] for x in base["items"])
        assert ids == list(dict.fromkeys(x["row_id"] for x in get(sort="made")["items"]))  # nothing placed: the newest first
        want = [ids[-1]]
        again = list(dict.fromkeys(x["row_id"] for x in get(sort="custom", custom=",".join(want + ["ffffffff"]))["items"]))
        assert again[:1] == want and again[1:] == [i for i in ids if i not in want]  # an id no row has changes nothing


def test_the_preview_says_what_a_running_node_is_doing():
    """The preview's pill names the stage: standard nodes by what they do, any other by its title."""
    from app import live
    g = {"1": {"class_type": "VAEDecode"}, "2": {"class_type": "KSamplerAdvanced"}, "3": {"class_type": "CheckpointLoaderSimple"},
         "4": {"class_type": "LoraLoaderModelOnly"}, "5": {"class_type": "CLIPTextEncodeSDXL"}, "6": {"class_type": "VAEEncodeTiled"},
         "7": {"class_type": "SaveImage"}, "8": {"class_type": "SomePackNode", "_meta": {"title": "Remove background"}}}
    assert [live._stage(g, k) for k in "12345678"] == ["VAE decode", "Sampling", "Loading model", "Loading LoRA", "Encoding prompt",
                                                    "VAE encode", "Saving", "Remove background"]
    assert live._stage(g, None) is None and live._stage(g, "99") is None


def test_a_number_filter_takes_ranges_and_values_typed_in_its_search():
    """Seed, CFG and Steps: a range typed in the search ("2-8", "5..7.5") is a pick like a value; a value no image
    has is fine too (nothing matches it). The old separate seed range still works."""
    import app.web as web
    with TestClient(web.app) as c:
        n = lambda **kw: c.get("/api/images", params={"meta": "any", "limit": 1000, **kw}).json()["total"]  # noqa: E731
        allc = c.get("/api/images", params={"meta": "with", "limit": 1000}).json()["items"]
        seeds = sorted({x["seed"] for x in allc if x["seed"] is not None})
        lo, hi = seeds[0], seeds[-1]
        assert n(seed=f"{lo}-{hi}") == n(seeds=f"{lo}-{hi}") == len([x for x in c.get("/api/images", params={"meta": "any", "limit": 1000}).json()["items"] if x["seed"] is not None and lo <= x["seed"] <= hi])
        assert n(seed="999999999") == 0 and n(seed="nonsense") == 0
        both = n(seed=[str(lo), f"{hi}-{hi}"])
        assert both == n(seed=str(lo)) + n(seed=str(hi)) or lo == hi
        cfgs = sorted({x["cfg"] for x in allc if x["cfg"] is not None})
        assert n(cfg=f"{cfgs[0]}..{cfgs[-1]}") >= len([x for x in allc if x["cfg"] is not None])
        a = next(x for x in c.get("/api/attributes").json()["attributes"] if x["id"] == "seed")
        assert a["spans"] and not next(x for x in c.get("/api/attributes").json()["attributes"] if x["id"] == "sampler")["spans"]


def test_a_filter_of_several_values_per_image_matches_any_or_all():
    """LoRA and tags (an image has several): any of the picked values by default, all of them with the switch. A
    filter of one value per image (Steps) has no switch."""
    import app.web as web
    with TestClient(web.app) as c:
        attrs = {x["id"]: x for x in c.get("/api/attributes").json()["attributes"]}
        assert [p["name"] for p in attrs["lora"]["params"] if p["mode"]] == ["lora_mode"] and [p["name"] for p in attrs["tags"]["params"] if p["mode"]] == ["tagmode"]
        assert not any(p["mode"] for p in attrs["steps"]["params"])
        items = c.get("/api/images", params={"meta": "with", "limit": 1000}).json()["items"]
        names = sorted({lo["name"] for x in items for lo in x["loras"]})
        n = lambda **kw: c.get("/api/images", params={"meta": "with", "limit": 1000, **kw}).json()["total"]  # noqa: E731
        one = names[0]
        both = [one, "(none)"]  # no image has a LoRA and none
        assert n(lora=both) == n(lora=one) + n(lora="(none)") and n(lora=both, lora_mode="all") == 0
        assert n(lora=one, lora_mode="all") == n(lora=one)


def test_kept_queued_and_trashed_are_three_switches():
    """Kept (on by default), Queued and Trashed each add their images; the trash alone is Trashed alone. An older
    address's meta=trash still means the trash alone. All off: nothing."""
    import app.web as web
    with TestClient(web.app) as c:
        n = lambda **kw: c.get("/api/images", params={"meta": "", "limit": 1, **kw}).json()["total"]  # noqa: E731
        kept, trash = n(), n(kept="0", trashed="1")
        assert n(trashed="1") == kept + trash and n(kept="0") == 0
        assert n(meta="trash") == trash


def test_clean_up_finds_and_deletes_what_no_image_uses():
    """Prompts no image or job has any more, collections and tags only they carried, and what deleted images had of
    their own: listed, then deleted on demand. What any image uses (kept, trashed, queued) stays."""
    import app.web as web
    with TestClient(web.app) as c:
        if c.get("/api/facets").json()["counts"]["total"] == 0:
            make_demo(TMP / "images")
            c.post("/api/jobs/scan"); _wait(c)
        con = db.connect()
        used = con.execute("SELECT prompt_hash, sha256 FROM images WHERE profile = 0 AND prompt_hash IS NOT NULL LIMIT 1").fetchone()
        gone = "f" * 64
        con.execute("INSERT OR IGNORE INTO prompts (profile, hash, text, first_seen) VALUES (0, ?, 'a lighthouse at dusk', 1)", (gone,))
        rows = [("collection", "prompt", gone, "seaside/lighthouses"), ("tags", "prompt", gone, "dusk-only"),
                ("tags", "prompt", used["prompt_hash"], "keeper"), ("tags", "image", "e" * 64, "keeper"),  # keeper: also on a used prompt
                ("stars", "image", "e" * 64, 4)]
        con.executemany("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (0, ?, ?, ?, ?, 1)", rows)
        con.commit()
        f = c.get("/api/cleanup").json()
        assert f["prompts"]["n"] >= 1 and any("lighthouse" in n for n in f["prompts"]["names"]), f["prompts"]
        assert "seaside/lighthouses" in f["collections"]["names"] and "dusk-only" in f["tags"]["names"]
        assert "keeper" not in f["tags"]["names"] and f["leftovers"]["n"] >= 1
        assert c.post("/api/cleanup", json={"kinds": ["nonsense"]}).status_code == 422
        out = c.post("/api/cleanup", json={"kinds": ["collections", "tags", "leftovers", "prompts"]}).json()
        assert out["prompts"] >= 1 and out["collections"] >= 1 and out["tags"] >= 1 and out["leftovers"] >= 1
        again = c.get("/api/cleanup").json()
        assert all(again[k]["n"] == 0 for k in ("prompts", "collections", "tags", "leftovers")), again
        con = db.connect()
        assert not con.execute("SELECT 1 FROM prompts WHERE hash = ?", (gone,)).fetchone()
        assert con.execute("SELECT 1 FROM attribute_values WHERE target = ? AND value = 'keeper'", (used["prompt_hash"],)).fetchone()
        assert con.execute("SELECT 1 FROM prompts WHERE hash = ?", (used["prompt_hash"],)).fetchone()


def test_clean_up_takes_a_prompts_collection_its_images_all_left():
    """A prompt's collection that none of its images has (each was given its own), with no job waiting: the sidebar
    counts it empty, and Clean up lists it. Cleaned, the prompt takes the collection its images share; when they
    differ, it has none. A collection its images do show is left alone."""
    import app.web as web
    with TestClient(web.app) as c:
        if c.get("/api/facets").json()["counts"]["total"] == 0:
            make_demo(TMP / "images")
            c.post("/api/jobs/scan"); _wait(c)
        con = db.connect()
        two = con.execute("""SELECT prompt_hash FROM images WHERE profile = 0 AND prompt_hash IS NOT NULL
                             GROUP BY prompt_hash HAVING COUNT(*) >= 2 LIMIT 2""").fetchall()
        assert len(two) == 2, "the demo has prompts with two images or more"
        same, mixed = two[0][0], two[1][0]
        shas = lambda h: [r[0] for r in con.execute("SELECT sha256 FROM images WHERE profile = 0 AND prompt_hash = ?", (h,))]  # noqa: E731
        put = lambda kind, t, v: con.execute("INSERT OR REPLACE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (0, 'collection', ?, ?, ?, 1)", (kind, t, v))  # noqa: E731
        for h in (same, mixed):  # what earlier tests gave them
            con.execute(f"DELETE FROM attribute_values WHERE profile = 0 AND attr = 'collection' AND target IN ({','.join('?' * (len(shas(h)) + 1))})", [h, *shas(h)])
        put("prompt", same, "left/behind"); put("prompt", mixed, "left/too")
        for s in shas(same):
            put("image", s, "moved/here")
        for i, s in enumerate(shas(mixed)):
            put("image", s, f"split/{i % 2}")
        con.commit()
        names = c.get("/api/cleanup").json()["collections"]["names"]
        assert "left/behind" in names and "left/too" in names and "moved/here" not in names, names
        c.post("/api/cleanup", json={"kinds": ["collections"]})
        con = db.connect()
        prompt_coll = lambda h: con.execute("SELECT value FROM attribute_values WHERE profile = 0 AND attr = 'collection' AND kind = 'prompt' AND target = ?", (h,)).fetchone()  # noqa: E731
        assert prompt_coll(same)[0] == "moved/here" and prompt_coll(mixed) is None
        assert not con.execute("SELECT 1 FROM attribute_values WHERE value IN ('left/behind', 'left/too')").fetchone()
        assert {r[0] for r in con.execute(f"SELECT value FROM attribute_values WHERE kind = 'image' AND target IN ({','.join('?' * len(shas(same)))})", shas(same))} == {"moved/here"}

def _artifact_job(con, pid: str, graph: dict) -> None:
    con.execute("INSERT INTO queue (id, position, state, graph, created_at, profile) VALUES (?, 0, 'done', ?, ?, 0)", (pid, json.dumps(graph), time.time()))
    con.commit()


def _stage_artifact(node: str, pid: str, n: int, color=(200, 30, 30)) -> Path:
    from PIL import Image

    from app import context
    f = context.settings.staging_dir / ".artifacts" / f"cs-{node}~{pid[:8]}_{n:05d}_.png"
    f.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 48), color).save(f)
    os.utime(f, (time.time() - 10, time.time() - 10))  # written a while ago: settled
    return f


def test_a_jobs_kept_pictures_are_its_images_artifacts_not_gallery_images():
    """A Keep as artifact node's files are named into the staging folder's .artifacts/ (jobqueue.in_space), never
    filed as images; the watcher moves them beside their job's other artifacts, named by the node's label, and the
    image that job made lists them in order, each with its file and a thumbnail."""
    import app.web as web
    from app import artifacts, context, jobqueue
    pid = "a1b2c3d4" + "0" * 24
    graph = {"5": {"class_type": "ShelfArtifact", "inputs": {"label": "Before hires pass", "filename_prefix": "x", "images": ["4", 0]}},
             "9": {"class_type": "ShelfArtifact", "_meta": {"title": "Before faces"}, "inputs": {"label": " ", "filename_prefix": "x", "images": ["8", 0]}},
             "12": {"class_type": "SaveImage", "inputs": {"filename_prefix": "x", "images": ["11", 0]}}}
    named = jobqueue.in_space(graph, "me", pid)
    assert named["5"]["inputs"]["filename_prefix"] == "me/.artifacts/cs-5~a1b2c3d4" and named["12"]["inputs"]["filename_prefix"] == "me/cs-12~a1b2c3d4"
    with TestClient(web.app) as c:
        con = db.connect()
        _artifact_job(con, pid, graph)
        staged = [_stage_artifact("5", pid, 1), _stage_artifact("9", pid, 2, (30, 200, 30))]
        before = c.get("/api/images").json()["total"]
        assert artifacts.file_staged(con, context.settings) == [pid]
        assert not any(f.exists() for f in staged) and c.get("/api/images").json()["total"] == before  # not in the gallery
        it = c.get("/api/images", params={"limit": 1, "sort": "old"}).json()["items"][0]
        assert c.get(f"/api/images/{it['id']}/artifacts").json() == []  # no job of the queue made it
        con.execute("UPDATE images SET job = ? WHERE id = ?", (pid, it["id"]))
        con.commit()
        got = c.get(f"/api/images/{it['id']}/artifacts").json()
        assert [(a["label"], a["kind"], a["ord"], a["width"]) for a in got] == [("Before hires pass", "step", 1, 64), ("Before faces", "step", 2, 64)]
        assert c.get(got[0]["file"]).status_code == 200 and c.get(got[1]["thumb"]).headers["content-type"] == "image/webp"
        assert Path(db.connect().execute("SELECT path FROM artifacts WHERE id = ?", (got[0]["id"],)).fetchone()[0]).parent == artifacts.folder(context.settings) / pid
        con.execute("UPDATE images SET job = NULL WHERE id = ?", (it["id"],))
        con.commit()


def test_an_enhanced_image_keeps_its_original_as_an_artifact_and_deleting_it_takes_them_all():
    """When an enhancement's image arrives, the image it started from leaves the gallery and becomes its first
    artifact, after the pictures kept on the way to it (Enhance > Result says so; on by default). Deleting the
    enhanced image for good deletes its artifacts, files and all."""
    import app.web as web
    from app import context, events
    with TestClient(web.app) as c:
        con = db.connect()
        first, made = "b1b2c3d4" + "0" * 24, "c1b2c3d4" + "0" * 24
        _artifact_job(con, first, {"3": {"class_type": "ShelfArtifact", "inputs": {"label": "Before hires pass"}}})
        _artifact_job(con, made, {"7": {"class_type": "ShelfArtifact", "inputs": {"label": "Before faces"}}})
        _stage_artifact("3", first, 1)
        _stage_artifact("7", made, 1)
        from app import artifacts
        artifacts.file_staged(con, context.settings)
        items = c.get("/api/images", params={"limit": 2, "sort": "old"}).json()["items"]
        original, enhanced = items[0]["id"], items[1]["id"]
        src = Path(c.get(f"/api/images/{original}").json()["full_path"])
        con.execute("UPDATE images SET job = ? WHERE id = ?", (first, original))
        con.execute("UPDATE images SET job = ? WHERE id = ?", (made, enhanced))
        con.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, created, kind) VALUES (?, 'e', ?, 0, 'enhance')", (made, original))
        con.commit()
        total = c.get("/api/images").json()["total"]
        events.emit("image.arrived", 0, id=enhanced, sha="x", job=made)  # the enhanced image arrived
        events.drain()
        got = c.get(f"/api/images/{enhanced}/artifacts").json()
        assert [(a["label"], a["kind"]) for a in got] == [("Before hires pass", "step"), ("Original", "original"), ("Before faces", "step")]
        assert c.get(f"/api/images/{original}").status_code == 404 and c.get("/api/images").json()["total"] == total - 1
        assert not src.exists() and c.get(got[1]["file"]).status_code == 200
        files = [Path(r[0]) for r in db.connect().execute("SELECT path FROM artifacts WHERE job = ?", (made,))]
        it = c.get(f"/api/images/{enhanced}").json()
        assert c.post("/api/images/delete", json={"items": [{"id": enhanced, "v": it["v"]}], "for_good": True}).json()["destroyed"] == 1
        events.drain()
        assert not db.connect().execute("SELECT 1 FROM artifacts WHERE job IN (?, ?)", (first, made)).fetchone()
        assert files and not any(f.exists() for f in files)


def test_what_a_result_was_made_from_is_its_artifact_and_each_side_keeps_its_own_life():
    """A video made from a picture: the picture the job was given is its first artifact (Started from), forked, and
    stays in the gallery. An enhancement whose original stays in the gallery (its window's choice): the original is its
    artifact too. Deleting the result for good takes its artifacts, never the originals; deleting an original
    leaves the artifact."""
    import app.web as web
    from app import events
    with TestClient(web.app) as c:
        con = db.connect()
        video_job, enh_job = "f71b2c3d" + "0" * 24, "f72b2c3d" + "0" * 24
        items = c.get("/api/images", params={"limit": 4, "sort": "old"}).json()["items"]
        picture, video, original, enhanced = (i["id"] for i in items)
        pic_path = Path(c.get(f"/api/images/{picture}").json()["full_path"])
        orig_path = Path(c.get(f"/api/images/{original}").json()["full_path"])
        con.execute("INSERT INTO queue (id, position, state, graph, created_at, profile, inputs) VALUES (?, 0, 'done', '{}', ?, 0, ?)",
                    (video_job, time.time(), json.dumps([[str(pic_path), "start.png"]])))
        _artifact_job(con, enh_job, {})
        con.execute("UPDATE images SET job = ? WHERE id = ?", (video_job, video))
        con.execute("UPDATE images SET job = ? WHERE id = ?", (enh_job, enhanced))
        con.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, created, kind, keep_source) VALUES (?, 'e', ?, 0, 'enhance', 1)",
                    (enh_job, original))  # its window's choice: the original stays in the gallery too
        con.commit()
        events.emit("image.arrived", 0, id=video, sha="x", job=video_job)
        events.emit("image.arrived", 0, id=video, sha="x", job=video_job)  # a second file of the same job: kept once
        events.emit("image.arrived", 0, id=enhanced, sha="y", job=enh_job)
        events.drain()
        got = c.get(f"/api/images/{video}/artifacts").json()
        assert [(a["label"], a["kind"]) for a in got] == [("Started from", "input")]
        assert [(a["label"], a["kind"]) for a in c.get(f"/api/images/{enhanced}/artifacts").json()] == [("Original", "original")]
        assert c.get(f"/api/images/{picture}").status_code == 200 and c.get(f"/api/images/{original}").status_code == 200  # still in the gallery
        kept = Path(db.connect().execute("SELECT path FROM artifacts WHERE job = ?", (video_job,)).fetchone()[0])
        assert kept.read_bytes() == pic_path.read_bytes() and kept != pic_path
        # the result deleted for good: its artifact goes, the picture stays
        it = c.get(f"/api/images/{video}").json()
        c.post("/api/images/delete", json={"items": [{"id": video, "v": it["v"]}], "for_good": True})
        events.drain()
        assert not kept.exists() and pic_path.exists()
        # an original deleted for good: the enhanced image's artifact stays
        art = Path(db.connect().execute("SELECT path FROM artifacts WHERE job = ?", (enh_job,)).fetchone()[0])
        it = c.get(f"/api/images/{original}").json()
        c.post("/api/images/delete", json={"items": [{"id": original, "v": it["v"]}], "for_good": True})
        events.drain()
        assert not orig_path.exists() and art.exists() and c.get(f"/api/images/{enhanced}/artifacts").json()


def test_an_extension_keeps_the_video_before_and_can_be_undone_or_tried_again(monkeypatch):
    """Extend: the video before leaves the gallery as an artifact of the longer one, after its own artifacts; a second
    try of the same video gets them too. Undo extension puts the video before back where it was, with its own
    artifacts, and the extension in the trash; the second try keeps its copies. A try made again from a video
    before gets the way to it."""
    import app.web as web
    from app import artifacts, context, events
    from app.states import IMG
    with TestClient(web.app) as c:
        con = db.connect()
        first, e1, e2, e3 = ("a7b2c3d4" + "0" * 24, "a8b2c3d4" + "0" * 24, "a9b2c3d4" + "0" * 24, "aab2c3d4" + "0" * 24)
        for j in (e1, e2, e3):
            _artifact_job(con, j, {})
        _artifact_job(con, first, {"3": {"class_type": "ShelfArtifact", "inputs": {"label": "Before hires pass"}}})
        _stage_artifact("3", first, 1)
        artifacts.file_staged(con, context.settings)
        items = c.get("/api/images", params={"limit": 4, "sort": "old"}).json()["items"]
        video, one, two, three = (i["id"] for i in items)
        src = Path(c.get(f"/api/images/{video}").json()["full_path"])
        for iid, j in ((video, first), (one, e1), (two, e2), (three, e3)):
            con.execute("UPDATE images SET job = ? WHERE id = ?", (j, iid))
        for j in (e1, e2):
            con.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, created, kind) VALUES (?, 'x', ?, 0, 'extend')", (j, video))
        con.commit()
        said, emit = [], events.emit
        monkeypatch.setattr(events, "emit", lambda name, profile=None, /, **d: (said.append((name, d)), emit(name, profile, **d))[1])
        events.emit("image.arrived", 0, id=one, sha="x", job=e1)  # the first try arrived, the second still under way
        events.drain()
        # what showed the video before shows the extension, told before the video before leaves the gallery
        names = [n for n, _ in said]
        assert ("image.followed", {"was": video, "now": one}) in said and names.index("image.followed") < names.index("image.gone")
        chain = [("Before hires pass", "step"), ("Before extending", "extended")]
        got = lambda iid: [(a["label"], a["kind"]) for a in c.get(f"/api/images/{iid}/artifacts").json()]  # noqa: E731
        assert got(one) == chain and got(two) == chain and c.get(f"/api/images/{video}").status_code == 404 and not src.exists()
        events.emit("image.arrived", 0, id=two, sha="x", job=e2)
        events.drain()
        assert got(two) == chain  # the second try: the same, once
        # tried again from the video before (the second try's copy): the way to it
        before = c.get(f"/api/images/{two}/artifacts").json()[1]["id"]
        # (the try made again chosen to stay: Keep the current video)
        con.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, source_artifact, created, kind, keep_source) VALUES (?, 'x', ?, ?, 0, 'extend', 1)", (e3, two, before))
        con.commit()
        events.emit("image.arrived", 0, id=three, sha="x", job=e3)
        events.drain()
        assert got(three) == chain
        assert db.connect().execute("SELECT missing FROM images WHERE id = ?", (two,)).fetchone()[0] == IMG.PRESENT
        cards = {i["id"]: i for i in c.get("/api/images", params={"limit": 4, "sort": "old"}).json()["items"]}
        assert cards[two]["extended_from"] == before and cards[three]["extended_from"] is not None  # its menu knows, without asking
        assert c.get(f"/api/images/{two}").json()["extended_from"] == before  # the side panel's too
        # undone: the video before back where it was, with its own artifacts; the first try in the trash
        r = c.post(f"/api/images/{one}/undo-extension")
        assert r.status_code == 200, r.text
        back = r.json()["id"]
        assert src.exists() and c.get(f"/api/images/{back}").status_code == 200 and got(back) == [("Before hires pass", "step")]
        assert db.connect().execute("SELECT missing FROM images WHERE id = ?", (one,)).fetchone()[0] == IMG.TRASHED
        assert got(two) == chain and all(Path(p).exists() for (p,) in db.connect().execute("SELECT path FROM artifacts WHERE job = ?", (e2,)))
        assert c.post(f"/api/images/{back}/undo-extension").status_code == 422  # not made by extending
        # tried again with the current video not kept (the default): the try made again goes to the trash, once
        e4 = "abb2c3d4" + "0" * 24
        _artifact_job(con, e4, {})
        four = c.get("/api/images", params={"limit": 5, "sort": "old"}).json()["items"][4]["id"]
        con.execute("UPDATE images SET job = ? WHERE id = ?", (e4, four))
        con.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, source_artifact, created, kind) VALUES (?, 'x', ?, ?, 0, 'extend')", (e4, three, before))
        con.commit()
        events.emit("image.arrived", 0, id=four, sha="x", job=e4)
        events.drain()
        assert got(four) == chain and db.connect().execute("SELECT missing FROM images WHERE id = ?", (three,)).fetchone()[0] == IMG.TRASHED
        c.post("/api/images/restore", json={"ids": [one, three]})
        con.execute("UPDATE images SET job = NULL WHERE id = ?", (four,))
        for iid in (back, one, two, three):
            con.execute("UPDATE images SET job = NULL WHERE id = ?", (iid,))
        con.commit()


def test_a_trimmed_video_takes_the_originals_place_and_keeps_it_as_an_artifact():
    """Trim: the part between start and end, in the original's place (its date, its stars), the original kept as
    Before trimming; Restore puts the original back."""
    import av

    import app.web as web
    from app import context
    from app import jobs as jobs_mod
    from tests.samples import write_mp4
    with TestClient(web.app) as c:
        video = write_mp4(TMP / "images" / "trim-test.mp4", {"1": {"class_type": "X", "inputs": {}}}, frames=16)
        jobs_mod.run_now("scan", context.settings)
        vid = next(i for i in c.get("/api/images", params={"limit": 500, "kind": "videos"}).json()["items"] if i["path"].endswith("trim-test.mp4"))
        made = vid["made_at"] if "made_at" in vid else None
        c.post("/api/images/rate", json={"ids": [vid["id"]], "stars": 4})
        try:
            detail = c.get(f"/api/images/{vid['id']}").json()
            assert detail["frame_count"] == 16 and detail["fps"] > 0  # Trim knows the length without the player
            assert c.post(f"/api/x/trim/videos/{vid['id']}", json={"start": 1.0, "end": 0.5}).status_code == 422
            r = c.post(f"/api/x/trim/videos/{vid['id']}", json={"start": 0.5, "end": 1.25})
            assert r.status_code == 200, r.text
            new = c.get(f"/api/images/{r.json()['id']}").json()
            with av.open(new["full_path"]) as f:
                assert len(list(f.decode(video=0))) == 7
            assert c.get(f"/api/images/{vid['id']}").status_code == 404 and not video.exists()
            assert [(a["label"], a["kind"]) for a in c.get(f"/api/images/{new['id']}/artifacts").json()] == [("Before trimming", "original")]
            assert new["stars"] == 4 and (made is None or new.get("made_at") == made)
            kept = c.get(f"/api/images/{new['id']}/artifacts").json()[0]["id"]
            back = c.post(f"/api/artifacts/{kept}/restore").json()["id"]
            assert video.exists() and c.get(f"/api/images/{back}").status_code == 200
        finally:
            for f in (TMP / "images").glob("trim-test*"):
                f.unlink()
            jobs_mod.run_now("scan", context.settings)


def test_videos_merged_are_one_new_video_beside_them():
    """Merge: the videos one after another, each whole or a part of it, as a new video that is the first one's in what
    it carries. A video of another size takes the first one's. The videos merged stay."""
    import av

    import app.web as web
    from app import context
    from app import jobs as jobs_mod
    from tests.samples import write_mp4
    with TestClient(web.app) as c:
        g = {"1": {"class_type": "X", "inputs": {}}}
        write_mp4(TMP / "images" / "merge-test a.mp4", g, frames=16)
        write_mp4(TMP / "images" / "merge-test b.mp4", g, frames=8, size=(48, 64))
        jobs_mod.run_now("scan", context.settings)
        try:
            vids = {i["path"].rsplit(" ", 1)[1][0]: i for i in c.get("/api/images", params={"limit": 500, "kind": "videos"}).json()["items"] if "merge-test" in i["path"]}
            a, b = vids["a"]["id"], vids["b"]["id"]
            c.post("/api/images/rate", json={"ids": [a], "stars": 3})
            assert c.post("/api/x/merge/videos", json={"parts": [{"id": a}]}).status_code == 422  # one video is not a merge
            assert c.post("/api/x/merge/videos", json={"parts": [{"id": a, "start": 1.0, "end": 0.5}, {"id": b}]}).status_code == 422
            assert c.post("/api/x/merge/videos", json={"parts": [{"id": a}, {"id": 987654321}]}).status_code == 422
            r = c.post("/api/x/merge/videos", json={"parts": [{"id": b, "start": 0.5}, {"id": a, "start": 0.5, "end": 1.25}, {"id": b}], "fit": "bars"})
            assert r.status_code == 200, r.text
            new = c.get(f"/api/images/{r.json()['id']}").json()
            with av.open(new["full_path"]) as f:
                v = f.streams.video[0]
                assert (v.codec_context.width, v.codec_context.height) == (48, 64) and "prompt" in f.metadata  # the first one's size and metadata
                assert len(list(f.decode(video=0))) == 4 + 7 + 8
            assert new["full_path"].endswith("merge-test b merged.mp4") and new["id"] not in (a, b)
            assert c.get(f"/api/images/{a}").status_code == 200 and c.get(f"/api/images/{b}").status_code == 200  # the videos merged stay
        finally:
            for f in (TMP / "images").glob("merge-test*"):
                f.unlink()
            jobs_mod.run_now("scan", context.settings)


def test_a_new_task_from_an_image_leaves_it_in_the_gallery():
    """Only an enhancement takes its source as its original: a New task started from an image only starts from it."""
    import app.web as web
    from app import events
    with TestClient(web.app) as c:
        con = db.connect()
        items = c.get("/api/images", params={"limit": 2, "sort": "old"}).json()["items"]
        src, made, pid = items[0]["id"], items[1]["id"], "d1b2c3d4" + "0" * 24
        _artifact_job(con, pid, {})
        con.execute("UPDATE images SET job = ? WHERE id = ?", (pid, made))
        con.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, created, kind) VALUES (?, 't', ?, 0, 'task')", (pid, src))
        con.commit()
        events.emit("image.arrived", 0, id=made, sha="x", job=pid)
        events.drain()
        assert c.get(f"/api/images/{src}").status_code == 200 and c.get(f"/api/images/{made}/artifacts").json() == []
        con.execute("UPDATE images SET job = NULL WHERE id = ?", (made,))
        con.commit()


def test_a_finished_download_makes_the_engines_list_their_models_again(monkeypatch):
    """Workflows said a LoRA was missing for a minute after it came: the engine's list was the one from before. The
    lists are dropped before the download's end is said, so a page reading again on the news sees the file."""
    from app import context, manager
    dropped = []
    monkeypatch.setattr(context.comfy_client, "drop", lambda: dropped.append(1))
    manager._engines_look_again()
    assert dropped


def test_the_model_archive_routes(monkeypatch, tmp_path):
    """The archive's state for the page, and the moves root asks for: listed for the worker, never done in the
    request. With no archive or backup folder, a move is refused and says where to set one."""
    import app.web as web
    with TestClient(web.app) as c:
        r = c.post("/api/archive/move", json={"rels": ["checkpoints/SDXL/x.safetensors"], "action": "archive"})
        assert r.status_code == 409 and "Library > Models > Folders" in r.json()["detail"]
        from app import folders
        monkeypatch.setenv("MODELS2_ID", "abc")
        monkeypatch.setenv("MODELS2_DIR", "/mnt/archive/models")
        monkeypatch.setenv("MODELS2_ROLE", "archive")
        monkeypatch.setattr(folders, "MOUNTS", {2: tmp_path, 3: tmp_path / "3"})
        assert c.post("/api/archive/move", json={"rels": ["checkpoints/SDXL/x.safetensors"], "action": "archive"}).json() == {"ok": True}
        assert c.post("/api/archive/keep", json={"names": ["SDXL/y.safetensors"], "on": True}).json() == {"ok": True}
        s = c.get("/api/archive").json()
        assert (s["configured"], s["folder"], s["reachable"], s["kept"]) == (True, "/mnt/archive/models", False, ["y.safetensors"])
        assert [(m["rel"], m["action"], m["why"]) for m in s["moves"]] == [("checkpoints/SDXL/x.safetensors", "archive", "you")]
        assert c.post("/api/archive/move", json={"rels": ["x"], "action": "delete"}).status_code == 400
        c.post("/api/archive/dismiss", json={"rels": ["checkpoints/SDXL/x.safetensors"]})
        c.post("/api/archive/keep", json={"names": ["y.safetensors"], "on": False})
        s = c.get("/api/archive").json()
        assert s["moves"] == [] and s["kept"] == []


def test_a_template_applied_to_a_file_keeps_it_as_said_and_names_it_by_what_was_done():
    """Smoother motion on a video: the video before is the result's artifact, Before smoother motion; it leaves the
    gallery unless Keep the original was on in the window."""
    import app.web as web
    from app import events
    with TestClient(web.app) as c:
        con = db.connect()
        items = c.get("/api/images", params={"limit": 4, "sort": "old"}).json()["items"]
        for (src, made), keep, job in (((items[0]["id"], items[1]["id"]), 0, "f81b2c3d" + "0" * 24), ((items[2]["id"], items[3]["id"]), 1, "f82b2c3d" + "0" * 24)):
            _artifact_job(con, job, {})
            con.execute("UPDATE images SET job = ? WHERE id = ?", (job, made))
            con.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, created, kind, keep_source, what) VALUES (?, 's', ?, 0, 'apply', ?, 'Smoother motion')",
                        (job, src, keep))
            con.commit()
            events.emit("image.arrived", 0, id=made, sha="x", job=job)
            events.drain()
            assert [(a["label"], a["kind"]) for a in c.get(f"/api/images/{made}/artifacts").json()] == [("Before smoother motion", "original")]
            assert c.get(f"/api/images/{src}").status_code == (200 if keep else 404)


def test_a_video_extended_twice_and_undone_once_keeps_its_own_history(monkeypatch):
    """Extend, extend again, then Undo extension: the video back in the gallery is the one extended once, with the
    video before it as its artifact, so its extension can be tried again or undone too."""
    import app.web as web
    from app import events
    with TestClient(web.app) as c:
        con = db.connect()
        j1, j2, j3 = ("e1e2c3d4" + "0" * 24, "e2e2c3d4" + "0" * 24, "e3e2c3d4" + "0" * 24)
        for j in (j1, j2, j3):
            _artifact_job(con, j, {})
        v1, v2, v3 = (i["id"] for i in c.get("/api/images", params={"limit": 3, "sort": "old"}).json()["items"])
        for iid, j in ((v1, j1), (v2, j2), (v3, j3)):  # each file named by the job that saved it, as a job's file is, and each job given its source's file
            old = Path(con.execute("SELECT path FROM images WHERE id = ?", (iid,)).fetchone()[0])
            new = old.with_name(f"cs-9~{j[:8]}_00001_{old.suffix}")
            old.rename(new)
            con.execute("UPDATE images SET job = ?, path = ? WHERE id = ?", (j, str(new), iid))
        path = lambda iid: con.execute("SELECT path FROM images WHERE id = ?", (iid,)).fetchone()[0]  # noqa: E731
        con.execute("UPDATE queue SET inputs = ? WHERE id = ?", (json.dumps([[path(v1), "v1.mp4"]]), j2))
        con.execute("UPDATE queue SET inputs = ? WHERE id = ?", (json.dumps([[path(v2), "v2.mp4"]]), j3))
        con.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, created, kind) VALUES (?, 'x', ?, 0, 'extend')", (j2, v1))
        con.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, created, kind) VALUES (?, 'x', ?, 0, 'extend')", (j3, v2))
        con.commit()
        got = lambda iid: [(a["label"], a["kind"]) for a in c.get(f"/api/images/{iid}/artifacts").json()]  # noqa: E731
        try:
            events.emit("image.arrived", 0, id=v2, sha="x", job=j2)
            events.drain()
            assert got(v2) == [("Before extending", "extended")]
            events.emit("image.arrived", 0, id=v3, sha="x", job=j3)
            events.drain()
            assert got(v3) == [("Before extending", "extended")] * 2  # the first video, then the one extended once
            back = c.post(f"/api/images/{v3}/undo-extension").json()["id"]
            events.drain()  # what listens to the video coming back has run
            assert got(back) == [("Before extending", "extended")]  # its own: the first video
            card = c.get(f"/api/images/{back}").json()
            assert card["extended_from"] is not None  # so Retry extension and Undo extension are offered on it
            first = c.post(f"/api/images/{back}/undo-extension")
            assert first.status_code == 200 and got(first.json()["id"]) == []
        finally:
            con.execute("UPDATE images SET job = NULL WHERE job IN (?, ?, ?)", (j1, j2, j3))
            con.commit()
