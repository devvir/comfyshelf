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
