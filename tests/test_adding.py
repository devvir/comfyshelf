"""app/adding.py: a file of one's own goes where a new result goes, and arrives in the gallery as one."""
import io
import json
import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from app import adding, db, prefs

TMP = Path(os.environ["SCAN_DIRS"]).parent


def _jpeg(turned: bool = False) -> bytes:
    im = Image.new("RGB", (40, 20), (200, 120, 40))
    out = io.BytesIO()
    if turned:
        exif = Image.Exif()
        exif[0x0112] = 6  # the camera was held on its side
        im.save(out, "JPEG", exif=exif)
    else:
        im.save(out, "JPEG")
    return out.getvalue()


def test_a_photograph_becomes_a_png_turned_as_its_camera_said_and_says_its_collection(tmp_path):
    name, _ = adding.add(tmp_path, "mine", "holiday photo.JPG", _jpeg(turned=True), "family/1974")
    f = tmp_path / ".staging" / "mine" / name
    assert name.startswith("cs-added_") and name.endswith("_.png") and f.is_file()
    im = Image.open(f)
    assert im.format == "PNG" and im.size == (20, 40)                         # upright
    assert json.loads(im.text["comfyshelf"]) == {"labels": {"added": {"collection": "family/1974"}}}
    from app import arrival
    assert arrival.sent_with(f) == {"collection": "family/1974"}              # read as a job's file says its collection
    assert not list(f.parent.glob("*.part"))


def test_a_png_keeps_what_it_carries_and_a_video_its_bytes(tmp_path):
    info = PngInfo()
    info.add_text("prompt", '{"1": {"class_type": "KSampler", "inputs": {}}}')
    out = io.BytesIO()
    Image.new("RGB", (8, 8)).save(out, "PNG", pnginfo=info)
    plain, _ = adding.add(tmp_path, "mine", "made elsewhere.png", out.getvalue())
    assert (tmp_path / ".staging" / "mine" / plain).read_bytes() == out.getvalue()   # nothing to add: its own bytes
    filed, _ = adding.add(tmp_path, "mine", "made elsewhere.png", out.getvalue(), "elsewhere")
    assert filed != plain
    im = Image.open(tmp_path / ".staging" / "mine" / filed)
    assert im.text["prompt"].startswith('{"1"') and "elsewhere" in im.text["comfyshelf"]   # its workflow, and the collection
    video, _ = adding.add(tmp_path, "mine", "../../clip one.MP4", b"\x00\x00\x00\x18ftypmp42", "family")
    assert video.startswith("clip-one-") and video.endswith(".mp4") and "/" not in video
    assert (tmp_path / ".staging" / "mine" / video).read_bytes() == b"\x00\x00\x00\x18ftypmp42"


def test_what_is_not_a_picture_or_a_video_is_refused_with_a_sentence(tmp_path):
    for name, data, said in (("notes.txt", b"hello", ".txt is not a kind of file ComfyShelf keeps."),
                             ("empty.png", b"", "The file is empty."),
                             ("broken.jpg", b"not a jpeg at all", "The file is not a picture ComfyShelf can read.")):
        with pytest.raises(adding.NotAdded) as e:
            adding.add(tmp_path, "mine", name, data)
        assert str(e.value) == said
    assert not (tmp_path / ".staging" / "mine").exists() or not list((tmp_path / ".staging" / "mine").iterdir())


def test_a_photograph_added_arrives_in_the_gallery_in_its_collection():
    import app.web as web
    from app import context
    db._local.__dict__.clear()
    db.init(context.settings.db_path)
    prefs.forget()
    for k, v in (("library.scan.min_age", 0), ("library.scan.every_minutes", 0), ("gallery.scores.on", False)):
        prefs.put(k, v)
    with TestClient(web.app) as c:
        before = c.get("/api/images", params={"collection": ["holidays"]}).json()["total"]
        r = c.post("/api/images/add", params={"name": "beach.jpg", "collection": "holidays"}, content=_jpeg())
        assert r.status_code == 200, r.text
        assert c.get(f"/api/images/added/{'0' * 64}").json() == {"id": None}
        assert c.post("/api/images/add", params={"name": "notes.txt"}, content=b"x").json()["detail"] == ".txt is not a kind of file ComfyShelf keeps."
        c.post("/api/jobs/scan")
        for _ in range(200):
            got = c.get("/api/images", params={"collection": ["holidays"]}).json()
            if got["total"] > before and not c.get("/api/jobs").json()["running"] and ".staging" not in got["items"][0]["path"]:
                break  # (read, and then filed: the two are not one step)
            time.sleep(0.05)
        assert got["total"] == before + 1, got["total"]
        it = got["items"][0]
        assert c.get(f"/api/images/added/{r.json()['sha256']}").json() == {"id": it["id"]}  # what the file became
        assert (it["width"], it["height"]) == (40, 20) and not it["has_meta"]
        # filed like a result, though it has no workflow: out of the staging folder, in its collection's folder
        assert ".staging" not in it["path"] and "/holidays/" in it["path"], it["path"]
        assert c.put("/api/attributes/collection/values", json={"images": [it["id"]], "value": "family"}).status_code == 200
        for _ in range(100):  # and it follows the collection it is given
            it = c.get(f"/api/images/{it['id']}").json()
            if "/family/" in it["path"]:
                break
            time.sleep(0.05)
        assert "/family/" in it["path"], it["path"]
        it = c.get("/api/images", params={"collection": ["family"]}).json()["items"][0]
        # (the run's library is shared with the files after this one: left as it was found)
        assert c.post("/api/images/delete", json={"items": [{"id": it["id"], "v": it["v"]}], "for_good": True}).status_code == 200
        assert c.get("/api/images", params={"collection": ["holidays"]}).json()["total"] == before


def test_a_file_added_goes_to_the_staging_folder_watched_also_with_the_output_folder_elsewhere(tmp_path, monkeypatch):
    import app.web as web
    from app import context
    from app.config import Settings
    s = Settings(scan_dirs=[tmp_path / "drive"], staging=tmp_path / "shelf" / "output" / ".staging", output_id="x")
    with TestClient(web.app) as c:
        monkeypatch.setattr(context, "settings", s)
        assert c.post("/api/images/add", params={"name": "beach.jpg"}, content=_jpeg()).status_code == 200
    assert len(list(s.staging_dir.rglob("cs-added_*.png"))) == 1 and not (tmp_path / "drive").exists()
