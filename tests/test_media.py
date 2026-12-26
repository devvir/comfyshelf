"""Videos in the library: indexed with what ComfyUI saved in them, a thumbnail from a frame, filed like images."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db, media, prefs, thumbs
from tests.samples import graph, write_mp4


def test_a_video_carries_its_prompt_and_its_size(tmp_path):
    v = write_mp4(tmp_path / "a.mp4", graph(seed=5))
    tags, w, h = media.info(v)
    assert json.loads(tags["prompt"]) == graph(seed=5)
    assert (w, h) == (64, 48) and media.is_video(v) and not media.is_video(tmp_path / "a.png")
    with media.picture(v) as im:
        assert im.size == (64, 48)
    assert media.duration(v) == 1.0 and media.duration(tmp_path / "a.png") is None  # 8 frames at 8 a second
    (tmp_path / "bad.mp4").write_bytes(b"not a video")
    assert media.duration(tmp_path / "bad.mp4") == -1  # kept as unreadable, so it is not read again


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
        # its length is kept when it comes in, and each card says it; one not known yet is read in the background
        cards = lambda: {x["id"]: x for x in c.get("/api/images", params={"kind": "videos"}).json()["items"]}  # noqa: E731
        assert r["duration"] == 1.0 and cards()[r["id"]]["duration"] == 1.0
        k = db.connect()
        k.execute("UPDATE images SET duration = NULL WHERE id = ?", (r["id"],))
        k.commit()
        assert cards()[r["id"]]["duration"] is None
        from app.background import durations
        durations._run()
        assert cards()[r["id"]]["duration"] == 1.0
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

    def at_(share):
        with media.picture(v, share) as im:
            return light(im)
    start, third, end = (at_(at) for at in (0, media.FRAME_AT, 0.99))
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
        assert c.get(f"/frame/{r['id']}/{thumbs.FRAMES}").status_code == 404
        assert c.get(f"/frame/{r['id']}/-1").status_code == 404
    finally:
        Path(r["path"]).unlink(missing_ok=True)
        k = db.connect()
        k.execute("DELETE FROM images WHERE id = ?", (r["id"],))
        k.execute("DELETE FROM prompts WHERE hash = ?", (r["prompt_hash"],))
        k.execute("DELETE FROM attribute_values WHERE target IN (?, ?)", (r["sha256"], r["prompt_hash"]))
        k.commit()
        staged.unlink(missing_ok=True)


def test_a_trimmed_video_keeps_the_frames_between_start_and_end_its_metadata_and_its_sound(tmp_path):
    import av
    import numpy as np

    from app import media
    src = tmp_path / "with sound.mp4"
    out = av.open(str(src), mode="w", options={"movflags": "use_metadata_tags"})
    out.metadata["prompt"] = json.dumps({"1": {"class_type": "X", "inputs": {}}})
    v, a = out.add_stream("libx264", rate=8), out.add_stream("aac", rate=16000)
    v.codec_context.width, v.codec_context.height, v.codec_context.pix_fmt = 64, 48, "yuv420p"
    for i in range(16):
        for p in v.encode(av.VideoFrame.from_ndarray(np.full((48, 64, 3), 10 + i * 15, np.uint8), format="rgb24")):
            out.mux(p)
    for k in range(32):  # two seconds of a tone
        f = av.AudioFrame.from_ndarray((np.sin(np.arange(1024) / 8.0)[None, :] * 0.3).astype(np.float32), format="fltp", layout="mono")
        f.sample_rate, f.pts = 16000, k * 1024
        for p in a.encode(f):
            out.mux(p)
    for st in (v, a):
        for p in st.encode():
            out.mux(p)
    out.close()
    dest = tmp_path / "trimmed.mp4"
    assert media.trim(src, dest, 0.5, 1.25) == 7
    with av.open(str(dest)) as c:
        frames = [round(float(f.time), 3) for f in c.decode(video=0)]
        assert frames == [0.0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75] and c.streams.audio and "prompt" in c.metadata
    import pytest
    with pytest.raises(ValueError):
        media.trim(src, tmp_path / "none.mp4", 5.0, 6.0)


def test_every_server_path_reaches_the_api():
    """The page's web servers (nginx in Docker, vite in development) pass only listed paths to the API; the rest is
    the page. A route under a path they do not list answers the page instead (the Frames strip once did)."""
    import re
    from pathlib import Path

    from app.web import app
    root = Path(__file__).resolve().parent.parent
    firsts = {r.path.split("/")[1] for r in app.routes if getattr(r, "path", "/").count("/") > 1 and not r.path.startswith(("/docs", "/openapi", "/redoc"))}
    nginx = set(re.search(r"location ~ \^/\(([^)]*)\)/", (root / "web/docker/default.conf.template").read_text()).group(1).split("|"))
    vite = (root / "web/vite.config.ts").read_text()
    for first in sorted(firsts):
        assert first in nginx, f"/{first}/ is not passed to the API by nginx (web/docker/default.conf.template)"
        assert vite.count(f"'/{first}': api") == 2, f"/{first}/ is not passed to the API by vite (web/vite.config.ts)"


def test_a_trimmed_video_has_the_engines_headers_and_colour_tags(tmp_path):
    """Trimmed as the engine encodes (ComfyUI's Save Video: H.264 at CRF 18, BT.709): an extension can join it to
    its new part by copying its frames (ComfyUI's Concatenate Video needs the same H.264 headers), and its colours
    are read back as they were written."""
    import av
    import numpy as np
    from av.video.reformatter import ColorPrimaries, ColorRange, ColorTrc, Colorspace

    from app import media
    src = tmp_path / "engine.mp4"
    with av.open(str(src), mode="w") as out:
        v = out.add_stream("libx264", rate=16)
        cc = v.codec_context
        cc.width, cc.height, cc.pix_fmt, cc.options = 128, 96, "yuv420p", {"crf": "18"}
        cc.color_primaries, cc.color_trc, cc.colorspace, cc.color_range = ColorPrimaries.BT709, ColorTrc.BT709, Colorspace.ITU709, ColorRange.MPEG
        for i in range(24):
            f = av.VideoFrame.from_ndarray(np.full((96, 128, 3), (200, 90 + i, 60), np.uint8), format="rgb24").reformat(format="yuv420p", dst_colorspace=Colorspace.ITU709)
            for p in v.encode(f):
                out.mux(p)
        for p in v.encode():
            out.mux(p)
    dest = tmp_path / "trimmed.mp4"
    media.trim(src, dest, 0.25, 1.0)
    with av.open(str(src)) as a, av.open(str(dest)) as b:
        x, y = a.streams.video[0].codec_context, b.streams.video[0].codec_context
        assert x.extradata == y.extradata
        assert (int(y.color_primaries), int(y.colorspace), int(y.color_range)) == (1, 1, 1)  # BT.709, TV range
