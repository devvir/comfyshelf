"""app/owned.py: a picture that is an extension's own is read like any picture, and is not in the gallery."""
import io
import time

from fastapi.testclient import TestClient
from PIL import Image

from app import context, db, owned, users
from app.states import IMG


def _picture(colour=(40, 160, 90), kind="JPEG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (48, 32), colour).save(out, kind)
    return out.getvalue()


def test_a_picture_kept_for_an_extension_is_read_by_its_id_and_the_gallery_never_lists_or_counts_it():
    from app import web
    from app.extension import library, pictures
    with TestClient(web.app) as c:
        before = c.get("/api/images", params={"meta": "all"}).json()["total"]
        counts = c.get("/api/counts").json() if c.get("/api/counts").status_code == 200 else None
        iid = pictures.keep("movies", "a place.jpg", _picture())
        assert pictures.keep("movies", "again.jpeg", _picture()) == iid  # the same picture: the same one
        row = library.file(iid)
        assert (row["width"], row["height"], row["missing"], row["owner"]) == (48, 32, IMG.OWNED, "movies") and row["path"].endswith(".png")
        assert str(owned.folder(context.settings, users.profile_id(), "movies")) in row["path"]
        assert not any(str(d) in row["path"] for d in context.settings.scan_dirs)  # outside what the library scans
        assert [r["id"] for r in pictures.of("movies")][:1] == [iid] and iid in library.files([iid])
        assert c.get(library.url("file", row)).status_code == 200 and c.get(library.url("thumb", row)).status_code == 200
        # not the gallery's: not listed (whatever is asked to be shown), not found by its hash, not counted
        for params in ({"meta": "all"}, {"meta": "all", "status": ["kept", "queued", "trash"]}, {"meta": "all", "q": row["sha256"][:16]}):
            got = c.get("/api/images", params=params).json()
            assert iid not in [x["id"] for x in got["items"]], params
        assert c.get("/api/images", params={"meta": "all"}).json()["total"] == before
        if counts is not None:
            assert c.get("/api/counts").json() == counts
        # another extension's are not this one's, and what is not a picture is refused saying why
        assert pictures.of("other") == []
        for name, data in (("notes.txt", b"x"), ("empty.png", b""), ("broken.png", b"not a picture")):
            try:
                pictures.keep("movies", name, data)
                raise AssertionError(name)
            except pictures.NotKept as e:
                assert str(e).endswith(".")
        # a picture of the gallery taken too: another one, and the gallery's stays, each with a life of its own
        sha = c.post("/api/images/add", params={"name": "mine.jpg"}, content=_picture((200, 30, 30))).json()["sha256"]
        mine = None
        for _ in range(200):  # filed by the watcher, as a new result is
            mine = c.get(f"/api/images/added/{sha}").json()["id"]
            if mine is not None:
                break
            time.sleep(0.05)
        mine, before = {"id": mine}, before + 1
        assert mine["id"] is not None
        taken = pictures.copy("movies", mine["id"])
        assert taken not in (None, mine["id"]) and pictures.copy("movies", mine["id"]) == taken and pictures.copy("movies", taken) == taken
        assert library.file(taken)["sha256"] == library.file(mine["id"])["sha256"] and library.file(taken)["path"] != library.file(mine["id"])["path"]
        assert c.get("/api/images", params={"meta": "all"}).json()["total"] == before and pictures.copy("movies", 10 ** 9) is None
        assert pictures.drop("movies", taken) and library.file(mine["id"])["missing"] == IMG.PRESENT  # dropped: the gallery's is there
        assert open(library.file(mine["id"])["path"], "rb").read()
        it = next(x for x in c.get("/api/images", params={"meta": "all", "limit": 500}).json()["items"] if x["id"] == mine["id"])
        assert c.post("/api/images/delete", json={"items": [{"id": it["id"], "v": it["v"]}], "for_good": True}).status_code == 200  # (left as it was found)
        assert c.get("/api/images", params={"meta": "all"}).json()["total"] == before - 1
        assert not pictures.drop("other", iid) and pictures.drop("movies", iid) and pictures.of("movies") == []
        assert db.connect().execute("SELECT 1 FROM images WHERE id = ?", (iid,)).fetchone() is None


def test_the_window_that_chooses_pictures_is_answered_cards_of_an_extensions_own():
    from app import web
    with TestClient(web.app) as c:
        assert c.get("/api/owned/nothing").status_code == 404
        assert c.get("/api/owned/movies").json() == []
        r = c.post("/api/owned/movies", params={"name": "C:\\pictures\\cafe.jpg"}, content=_picture((10, 20, 200)))
        assert r.status_code == 200, r.text
        kept = r.json()
        assert kept["thumb"] and kept["file"] and (kept["width"], kept["height"]) == (48, 32) and not kept["has_meta"]
        assert [x["id"] for x in c.get("/api/owned/movies").json()] == [kept["id"]]
        assert c.get(f"/api/images/{kept['id']}").json()["id"] == kept["id"]  # read by its id, as any picture
        assert c.post("/api/owned/movies", params={"name": "notes.txt"}, content=b"x").status_code == 400
        assert c.post("/api/owned/movies/of/999999999").status_code == 404
        assert c.delete(f"/api/owned/movies/{kept['id']}").json() == {"ok": True} and c.delete(f"/api/owned/movies/{kept['id']}").status_code == 404
        assert c.get("/api/owned/movies").json() == []


def test_a_picture_a_job_made_for_an_extension_is_its_own_as_it_arrives_and_never_stays_in_the_gallery():
    from app import web
    from app.extension import pictures
    with TestClient(web.app) as c:
        before, had = c.get("/api/images", params={"meta": "all"}).json()["total"], {r["id"] for r in pictures.of("movies")}
        sha = c.post("/api/images/add", params={"name": "made.jpg"}, content=_picture((3, 99, 180))).json()["sha256"]
        iid = None
        for _ in range(200):
            iid = c.get(f"/api/images/added/{sha}").json()["id"]
            if iid is not None:
                break
            time.sleep(0.05)
        assert iid is not None
        con = db.connect()
        assert not owned.arrived(con, context.settings, users.profile_id(), iid, "a-job-of-nobody")  # any other job's picture: the gallery's
        assert not owned.arrived(con, context.settings, users.profile_id(), iid, None)
        path = con.execute("SELECT path FROM images WHERE id = ?", (iid,)).fetchone()["path"]
        owned.expect(con, ["job-for-movies"], "movies", users.profile_id())
        assert owned.arrived(con, context.settings, users.profile_id(), iid, "job-for-movies")
        mine = [r for r in pictures.of("movies") if r["id"] not in had]
        assert len(mine) == 1 and mine[0]["sha256"] == sha and open(mine[0]["path"], "rb").read()
        assert c.get("/api/images", params={"meta": "all"}).json()["total"] == before  # gone from the gallery, and not to its trash
        assert c.get("/api/images", params={"meta": "all", "status": ["trash"]}).json()["total"] == 0 or iid not in [x["id"] for x in c.get("/api/images", params={"meta": "all", "status": ["trash"]}).json()["items"]]
        assert con.execute("SELECT 1 FROM images WHERE id = ?", (iid,)).fetchone() is None and not __import__("os").path.exists(path)
        assert pictures.drop("movies", mine[0]["id"])
        # asked for an extension there is not: refused
        assert c.post("/api/gen/submit", json={"blank": True, "owner": "nothing"}).status_code == 404


def test_a_quick_jobs_picture_that_is_there_before_it_is_said_whose_it_is_is_taken_all_the_same():
    """The jobs are queued, then said to be an extension's: a picture can arrive in between."""
    from app import web
    from app.extension import pictures
    with TestClient(web.app) as c:
        had = {r["id"] for r in pictures.of("movies")}
        sha = c.post("/api/images/add", params={"name": "early.jpg"}, content=_picture((200, 30, 90))).json()["sha256"]
        iid = None
        for _ in range(200):
            iid = c.get(f"/api/images/added/{sha}").json()["id"]
            if iid is not None:
                break
            time.sleep(0.05)
        con = db.connect()
        con.execute("UPDATE images SET job = 'an-early-job' WHERE id = ?", (iid,))  # arrived, as its job's
        con.commit()
        owned.expect(con, ["an-early-job", "another"], "movies", users.profile_id())
        mine = [r for r in pictures.of("movies") if r["id"] not in had]
        assert len(mine) == 1 and mine[0]["sha256"] == sha
        assert con.execute("SELECT 1 FROM images WHERE id = ?", (iid,)).fetchone() is None  # not the gallery's
        assert pictures.drop("movies", mine[0]["id"])


def test_a_picture_brought_for_one_task_is_kept_apart_from_the_gallery_and_let_go_once_no_task_needs_it():
    """The top bar's New task: an image from the device is for that task. It never shows in the gallery, New task
    reads it like any picture, and a week later it goes, unless a job that still waits was given it."""
    from app import web
    with TestClient(web.app) as c:
        before = c.get("/api/images", params={"meta": "all"}).json()["total"]
        r = c.post(f"/api/owned/{owned.TASKS}", params={"name": "old car.jpg"}, content=_picture((200, 30, 30)))
        assert r.status_code == 200, r.text
        iid = r.json()["id"]
        assert c.get("/api/images", params={"meta": "all"}).json()["total"] == before
        assert c.post("/api/owned/nobody", params={"name": "a.jpg"}, content=_picture()).status_code == 404  # an owner that is neither ComfyShelf's nor an extension
        d = db.connect()
        path = d.execute("SELECT path FROM images WHERE id = ?", (iid,)).fetchone()["path"]
        assert owned.spent(d) == 0  # just brought
        week = time.time() + owned.KEPT_FOR + 60
        d.execute("INSERT INTO queue (id, position, state, graph, created_at, inputs) VALUES ('waits', 1, 'waiting', '{}', 0, ?)", (f'[["{path}", "x.png"]]',))
        d.commit()
        assert owned.spent(d, week) == 0  # a job in line was given it
        d.execute("DELETE FROM queue WHERE id = 'waits'")
        d.commit()
        assert owned.spent(d, week) == 1 and d.execute("SELECT 1 FROM images WHERE id = ?", (iid,)).fetchone() is None
        from pathlib import Path
        assert not Path(path).exists()
