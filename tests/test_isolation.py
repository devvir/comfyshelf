"""Nothing of one space reaches another by an id, a file name or a count: the boundaries the second review crossed,
each kept closed here. root (with a password), alice and bob with a space each, and the guest."""
import pytest
from fastapi.testclient import TestClient

from app import access, db, prefs, users
from tests.conftest import TMP
from tests.samples import graph, label, write_png


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    import app.web as web
    from app import comfy, context
    from tests.fake_comfy import FakeComfy
    mp = pytest.MonkeyPatch()
    mp.setattr("app.routes.access._slow", lambda: None)
    mp.setattr("app.manager.set_remote", lambda on: None)  # no builder here to open the page to other devices
    mp.setattr("app.manager.remote", lambda: {"on": True, "address": "http://x"})
    db._local.__dict__.clear()
    db.init(context.settings.db_path)
    prefs.forget()
    for k, v in (("library.scan.min_age", 0), ("library.scan.every_minutes", 0), ("gallery.scores.on", False)):
        prefs.put(k, v)
    c = db.connect()
    for t in ("users", "profiles", "user_profiles", "queue", "submissions", "images", "attribute_values", "engine_files", "auto"):
        c.execute(f"DELETE FROM {t}")
    c.commit()
    access.setup()
    out = TMP / "images"
    fc = FakeComfy(out / ".staging", run_seconds=0.05)
    fc.paused = True
    srv = fc.serve()
    was = context.comfy_client
    context.comfy_client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    clients = []

    def client():
        x = TestClient(web.app)
        x.__enter__()
        clients.append(x)
        return x

    root = client()
    assert root.put("/api/access/password", json={"password": "r00t-passw"}).status_code == 200

    def user(name):
        made = root.post("/api/users", json={"name": name}).json()
        x = client()
        assert x.post("/api/access/sign-in", json={"name": name, "password": made["password"]}).status_code == 200
        assert x.put("/api/access/password", json={"password": name + "-password"}).status_code == 200
        return x

    alice, bob = user("alice"), user("bob")
    assert root.put("/api/access/reach", json={"level": "everywhere"}).status_code == 200
    root.put("/api/prefs", json={"key": "access.guest.on", "value": True})
    guest = client()
    assert guest.post("/api/access/sign-in/guest").status_code == 200
    for who, seed in (("alice", 1), ("bob", 2), ("root", 3)):
        write_png(out / f":{who}:" / f"{who}.png", graph(seed=seed, scene=f"{who} secret scene"), label=who)
    root.post("/api/jobs/scan")
    import time
    for _ in range(200):
        if not root.get("/api/jobs").json()["running"]:
            break
        time.sleep(0.05)
    img = {n: x.get("/api/images", params={"limit": 5}).json()["items"][0] for n, x in (("alice", alice), ("bob", bob), ("root", root))}
    try:
        yield {"root": root, "alice": alice, "bob": bob, "guest": guest, "img": img, "out": out, "fc": fc}
    finally:
        for x in clients:
            x.__exit__(None, None, None)
        srv.shutdown()
        context.comfy_client = was
        import shutil
        for who in ("alice", "bob", "guest"):  # what this module put in the library: gone, for the modules after it
            shutil.rmtree(out / f":{who}:", ignore_errors=True)
            shutil.rmtree(out / ".staging" / f":{who}:", ignore_errors=True)
        (out / ":root:" / "root.png").unlink(missing_ok=True)
        c = db.connect()
        for t in ("users", "profiles", "user_profiles", "queue", "submissions", "engine_files", "images", "attribute_values", "auto", "prompts", "counts"):
            c.execute(f"DELETE FROM {t}")
        c.commit()
        access.setup()
        access.forget()
        prefs.put("access.guest.on", None)
        prefs.put("access.where.level", None)
        access.leave_open()
        mp.undo()


def _as(client):
    from contextlib import contextmanager

    @contextmanager
    def cm():
        t = users.who.set(access.resolve(client.cookies.get(access.COOKIE)))
        try:
            yield
        finally:
            users.who.reset(t)
    return cm()


def _load(name):
    from app import canvas, context
    defs = context.comfy_client.object_info()
    job = {"1": {"class_type": "LoadImage", "inputs": {"image": name}}, "2": {"class_type": "SaveImage", "inputs": {"images": ["1", 0], "filename_prefix": "x"}}}
    return canvas.to_workflow(job, defs.get)


def test_a_canvas_job_loads_only_files_its_own_space_put_there(world):
    png = (world["out"] / ":alice:" / "alice.png").read_bytes()
    assert world["alice"].post("/api/canvas/upload", params={"name": "alice-face.png"}, content=png, headers={"content-type": "image/png"}).status_code == 200
    for other in (world["bob"], world["guest"]):
        r = other.post("/api/canvas/run", json={"workflow": _load("alice-face.png")})
        assert r.status_code == 422 and "not in your space" in r.json()["detail"], r.text
        assert other.post("/api/canvas/run", json={"workflow": _load("../output/:alice:/alice.png [output]")}).status_code == 422
    assert world["alice"].post("/api/canvas/run", json={"workflow": _load("alice-face.png")}).status_code == 200  # her own
    assert world["root"].post("/api/canvas/run", json={"workflow": _load("alice-face.png")}).status_code == 200   # root: any


def test_no_path_climbs_out_of_a_space_s_outputs(world):
    from app.routes import canvas as routes
    staged = world["out"] / ".staging" / ":alice:"
    staged.mkdir(parents=True, exist_ok=True)
    (staged / "cs-9_00001_.png").write_bytes((world["out"] / ":alice:" / "alice.png").read_bytes())
    for sub in (":alice:", ":bob:/../:alice:", ":bob:/..", "..\\:alice:"):
        assert world["bob"].get("/api/canvas/view", params={"filename": "cs-9_00001_.png", "type": "output", "subfolder": sub}).status_code == 404, sub
    with _as(world["bob"]):
        assert not routes._may_view("alice-face.png [input]", "output", ":bob:")
        assert not routes._may_view("../x.png", "output", ":bob:")


def test_roots_saved_workflows_are_roots_alone(world):
    from app import context, shelf
    folder = TMP / "wf-isolation" / "workflows"
    (folder / "shelf").mkdir(parents=True, exist_ok=True)
    import json
    (folder / "root-private.json").write_text(json.dumps(graph(seed=9, scene="ROOT PRIVATE PROMPT")))
    was = context.shelf
    context.shelf = shelf.Shelf(folder / "shelf")
    try:
        assert [f["path"] for f in world["root"].get("/api/workflows/files").json()] == ["root-private.json"]
        for other in (world["bob"], world["guest"]):
            assert other.get("/api/workflows/files").json() == []
        t = world["bob"].get("/api/gen/template", params={"image": world["img"]["bob"]["id"], "workflow": "file:root-private.json"}).json()
        assert "file:root-private.json" not in [w["name"] for w in t["workflows"]] and "ROOT PRIVATE" not in str(t)
    finally:
        context.shelf = was


def test_a_rating_or_an_enhancement_by_id_reaches_only_this_space(world, monkeypatch):
    from app import auto
    seen = []
    monkeypatch.setattr(auto, "rated", lambda c, ids, stars, client: seen.append(list(ids)))
    theirs = world["img"]["alice"]["id"]
    assert world["bob"].post("/api/images/rate", json={"ids": [theirs], "stars": 1}).json()["rated"] == 0
    from app import events
    events.drain()
    assert seen == []  # nothing rated: nothing follows
    sent = []
    monkeypatch.setattr(auto, "send", lambda c, ids, client, by_hand=False: sent.append(list(ids)) or {"sent": 0})
    world["bob"].post("/api/auto/run", json={"image_ids": [theirs]})
    assert sent == [[]]


def test_a_user_is_told_their_place_among_their_own_jobs_only(world):
    from app import jobqueue
    for who in ("root", "alice", "alice", "bob"):
        with _as(world[who]):
            jobqueue.add(db.connect(), graph(seed=100 + len(who)))
    q = world["bob"].get("/api/queue").json()
    assert [(j["number"], j["pos"]) for j in q["pending"]] == [(1, 1)] and q["paused"] is False and q["total"] == 1
    assert world["root"].get("/api/queue").json()["total"] >= 4
    world["root"].post("/api/queue/clear")


def test_counts_and_names_cover_one_space(world):
    assert world["bob"].get("/api/auto/preview").json()["of"] == 1                     # bob has one image
    assert world["bob"].get("/api/jobs").json()["result"] is None                      # the scan's totals count every space
    assert world["root"].get("/api/jobs").json()["result"] is not None
    hash_ = world["img"]["alice"]["prompt_hash"]
    world["bob"].put(f"/api/prompts/{hash_}", json={"alias": "stolen"})                # a prompt bob only knows the hash of
    assert "alice secret scene" not in world["bob"].get("/api/prompts").text


def test_the_session_cookie_stays_secure_over_https(world):
    import app.web as web
    with TestClient(web.app) as g:
        r = g.post("/api/access/sign-in/guest", headers={"x-forwarded-proto": "https"})
        assert "secure" in r.headers["set-cookie"].lower()


def test_root_without_a_password_is_signed_in_on_this_machine_only(world):
    import app.web as web
    c = db.connect()
    root = users.root(c)
    was = (root["pw_hash"], root["key"])
    c.execute("UPDATE users SET pw_hash = NULL WHERE id = ?", (root["id"],))
    c.commit()
    try:
        with TestClient(web.app) as here:
            assert here.get("/api/users").status_code == 200                                   # on the machine: root, as before
            lan = {"x-real-ip": "192.168.1.77"}
            assert here.get("/api/users", headers=lan).status_code == 401                      # another device: nobody
            assert here.post("/api/users", json={"name": "mallory"}, headers=lan).status_code == 401
            state = here.get("/api/access", headers=lan).json()
            assert (state["signed_in"], state["protected"]) == (False, False)                  # the page says to set a password on the machine
    finally:
        c.execute("UPDATE users SET pw_hash = ?, key = ? WHERE id = ?", (*was, root["id"]))
        c.commit()


def test_wrong_passwords_from_one_device_do_not_lock_the_owner_out(world):
    import app.web as web
    users.attempts._failed.clear()
    users.attempts_by_name._failed.clear()
    try:
        with TestClient(web.app) as stranger, TestClient(web.app) as owner:
            for _ in range(7):
                stranger.post("/api/access/sign-in", json={"name": "alice", "password": "nope-nope"}, headers={"x-real-ip": "203.0.113.9"})
            assert stranger.post("/api/access/sign-in", json={"name": "alice", "password": "alice-password"}, headers={"x-real-ip": "203.0.113.9"}).status_code == 429
            assert owner.post("/api/access/sign-in", json={"name": "alice", "password": "alice-password"}, headers={"x-real-ip": "198.51.100.4"}).status_code == 200
    finally:
        users.attempts._failed.clear()
        users.attempts_by_name._failed.clear()


def test_a_new_image_takes_the_values_of_its_own_space_s_job_only(world):
    """Two spaces queue the same graph, each job with stars of its own: a file arriving in one space becomes that
    space's queued row, with that job's stars, never the other's."""
    from app import placeholders
    from app.attributes import storage
    c = db.connect()
    a = c.execute("SELECT id FROM profiles WHERE slug = ':alice:'").fetchone()[0]
    b = c.execute("SELECT id FROM profiles WHERE slug = ':bob:'").fetchone()[0]
    sig = "s" * 64
    for pid, profile, stars in (("ja", a, 2), ("jb", b, 5)):
        c.execute("INSERT INTO images (sha256, size, mtime_ns, path, missing, gen_sig, profile) VALUES (?, 0, 0, ?, ?, ?, ?)",
                  (placeholders.sha_of(pid), f"job:{pid}", placeholders.QUEUED, sig, profile))
        storage.put(c, "stars", profile, "image", [placeholders.sha_of(pid)], [stars])
    iid = placeholders.arrived(c, sig, a, {"sha256": "sha-a", "missing": 0, "path": "alice/x.png"})
    c.commit()
    try:
        assert iid is not None and storage.image_values(c, "stars", a, "sha-a") == [2]
        assert storage.image_values(c, "stars", b, placeholders.sha_of("jb")) == [5]  # bob's job keeps its own
    finally:
        c.execute("DELETE FROM images WHERE sha256 IN ('sha-a', ?, ?)", (placeholders.sha_of("ja"), placeholders.sha_of("jb")))
        c.execute("DELETE FROM attribute_values WHERE target IN ('sha-a', ?, ?)", (placeholders.sha_of("ja"), placeholders.sha_of("jb")))
        c.commit()


def test_only_the_engines_page_reads_across(world):
    """ComfyUI's page (the engine's port on this machine) may read what is dragged onto its canvas. A page on any
    other port of this machine may not, nor another site's."""
    from urllib.parse import urlsplit
    from app import prefs
    c = world["root"]
    port = urlsplit(prefs.now().comfy.server.url).port
    allowed = lambda origin: c.get("/api/access", headers={"Origin": origin}).headers.get("access-control-allow-origin")
    assert allowed(f"http://testserver:{port}") == f"http://testserver:{port}"
    assert allowed(f"http://testserver:{port + 1}") is None and allowed("http://testserver") is None
    assert allowed(f"http://evil.example:{port}") is None and allowed("null") is None


def test_root_looks_and_deletes_in_another_users_own_space_and_changes_nothing_else(world):
    """In alice's own space root sees her images and may delete them (the machine and what is on it are root's to
    answer for). Root rates, labels, names, uploads and queues nothing there. In root's own space all of it works."""
    root, alice = world["root"], world["alice"]
    spaces = {p["name"]: p["id"] for p in root.get("/api/access").json()["profiles"]}
    assert root.put("/api/access/profile", json={"id": spaces["alice"]}).status_code == 200
    try:
        assert not root.get("/api/access").json()["can_add"]
        seen = {i["id"] for i in root.get("/api/images", params={"limit": 200}).json()["items"]}
        assert world["img"]["alice"]["id"] in seen  # looking works
        it = next(i for i in root.get("/api/images", params={"limit": 200}).json()["items"] if i["id"] == world["img"]["alice"]["id"])
        refused = [root.post("/api/images/rate", json={"ids": [it["id"]], "stars": 2}),
                   label(root, images=[it["id"]], collection="root-was-here"),
                   root.put("/api/attributes/tags/values", json={"images": [it["id"]], "value": ["x"]}),
                   root.put(f"/api/prompts/{it['prompt_hash']}", json={"alias": "named by root"}),
                   root.post("/api/canvas/upload", params={"name": "r.png"}, content=b"x", headers={"content-type": "image/png"}),
                   root.post("/api/auto/run", json={"ids": [it["id"]]})]
        assert [r.status_code for r in refused] == [403] * len(refused), [r.status_code for r in refused]
        assert "delete" in refused[0].json()["detail"]
        mine = next(i for i in alice.get("/api/images", params={"limit": 200}).json()["items"] if i["id"] == it["id"])
        assert not mine["stars"]  # nothing of it reached her image
        # deleting is root's to do: to the trash, back, and (below, in the trash) for good
        v = it["sha256"][:12] if "sha256" in it else it["v"]
        had = alice.get("/api/images").json()["total"]  # what other tests of this file gave her, too
        assert root.post("/api/images/delete", json={"items": [{"id": it["id"], "v": v}]}).json()["trashed"] == 1
        assert alice.get("/api/images").json()["total"] == had - 1
        assert root.post("/api/images/restore", json={"ids": [it["id"]]}).status_code == 200
        assert alice.get("/api/images").json()["total"] == had
    finally:
        assert root.put("/api/access/profile", json={"id": spaces["root"]}).status_code == 200
    mine = world["img"]["root"]
    assert root.post("/api/images/rate", json={"ids": [mine["id"]], "stars": 3}).status_code == 200
    assert root.post("/api/images/rate", json={"ids": [mine["id"]], "stars": 0}).status_code == 200
