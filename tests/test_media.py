"""Videos in the library: indexed with what ComfyUI saved in them, a thumbnail from a frame, filed like images."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db, media, prefs
from tests.samples import graph, write_mp4


def test_a_video_carries_its_prompt_and_its_size(tmp_path):
    v = write_mp4(tmp_path / "a.mp4", graph(seed=5))
    tags, w, h = media.info(v)
    assert json.loads(tags["prompt"]) == graph(seed=5)
    assert (w, h) == (64, 48) and media.is_video(v) and not media.is_video(tmp_path / "a.png")
    assert media.picture(v).size == (64, 48)


@pytest.fixture(scope="module")
def c():
    db._local.__dict__.clear()
    import app.web as web
    from app import context
    db.init(context.settings.db_path)
    prefs.forget()
    for k, v in (("library.scan.min_age", 0), ("library.scan.every_minutes", 0), ("gallery.scores.on", False)):
        prefs.put(k, v)
    with TestClient(web.app) as client:
        yield client


def test_a_video_the_engine_saved_comes_into_the_gallery_filed_with_its_thumbnail(c):
    from app import context, jobs
    staged = write_mp4(context.settings.staging_dir / ":root:" / "cs-11~8261d57a_00001_.mp4", graph(seed=4242, scene="waves on a black sand beach"))
    jobs.run_now("watch", context.settings)
    r = db.connect().execute("SELECT * FROM images WHERE seed = 4242").fetchone()
    try:
        assert r is not None and r["has_meta"] and r["positive"] and "waves" in r["positive"] and (r["width"], r["height"]) == (64, 48)
        assert "/videos/" in r["path"] and r["path"].endswith(".mp4") and not staged.exists()
        assert c.get(f"/thumb/{r['id']}").headers["content-type"] == "image/webp"
        got = c.get(f"/file/{r['id']}")
        assert got.status_code == 200 and got.headers["content-type"] == "video/mp4"
        # the gallery shows one kind at a time: images unless asked
        ids = lambda **p: {x["id"] for x in c.get("/api/images", params={"limit": 500, **p}).json()["items"]}  # noqa: E731
        assert r["id"] not in ids() and ids(kind="videos") == {r["id"]} and r["id"] in ids(kind="all")
        assert c.get("/api/images", params={"kind": "sounds"}).status_code == 400
    finally:  # the library is shared by the modules: the video leaves it
        if r is not None:
            Path(r["path"]).unlink(missing_ok=True)
            k = db.connect()
            k.execute("DELETE FROM images WHERE id = ?", (r["id"],))
            k.execute("DELETE FROM prompts WHERE hash = ?", (r["prompt_hash"],))
            k.execute("DELETE FROM attribute_values WHERE target IN (?, ?)", (r["sha256"], r["prompt_hash"]))
            k.commit()


def test_a_video_s_thumbnail_and_frames_come_from_through_it_not_its_start(tmp_path):
    """Each frame is brighter than the one before: a third of the way in is a third as bright, and the panel's five
    frames come one after another, evenly spaced."""
    from PIL import ImageStat
    from app import thumbs
    v = write_mp4(tmp_path / "b.mp4", None, frames=30)
    light = lambda im: ImageStat.Stat(im.convert("L")).mean[0]  # noqa: E731
    start, third, end = (light(media.picture(v, at)) for at in (0, media.FRAME_AT, 0.99))
    assert start < 30 and 70 < third < 115 and end > 220 and media.FRAME_AT == 1 / 3
    from PIL import Image
    seen = [light(Image.open(thumbs.frame(tmp_path / "thumbs", v, "f" * 64, i))) for i in range(thumbs.FRAMES)]
    assert seen == sorted(seen) and seen[-1] - seen[0] > 120


def test_the_side_panel_s_frames_are_served_for_a_video_only(c):
    from app import context, jobs
    staged = write_mp4(context.settings.staging_dir / ":root:" / "cs-12~8261d57b_00001_.mp4", graph(seed=4343, scene="a red kite over the dunes"), frames=20)
    jobs.run_now("watch", context.settings)
    r = db.connect().execute("SELECT * FROM images WHERE seed = 4343").fetchone()
    try:
        url = db.media_url("thumb", r["id"], r["sha256"])
        assert url.endswith("-2") and c.get(url).status_code == 200  # a thumbnail's address names how it is made
        got = c.get(f"/frame/{r['id']}/4", params={"v": url.split("v=")[1]})
        assert got.status_code == 200 and got.headers["content-type"] == "image/webp" and "immutable" in got.headers["cache-control"]
        assert c.get(f"/frame/{r['id']}/5").status_code == 404
        assert c.get(f"/frame/{r['id']}/-1").status_code == 404
    finally:
        Path(r["path"]).unlink(missing_ok=True)
        k = db.connect()
        k.execute("DELETE FROM images WHERE id = ?", (r["id"],))
        k.execute("DELETE FROM prompts WHERE hash = ?", (r["prompt_hash"],))
        k.execute("DELETE FROM attribute_values WHERE target IN (?, ?)", (r["sha256"], r["prompt_hash"]))
        k.commit()
        staged.unlink(missing_ok=True)
