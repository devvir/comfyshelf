"""Images that look alike over a large library: every image prepared for comparing (in the app, the background
worker does it as images arrive), then one image compared with all the others, by each measure that needs no model."""
from tests.stress.conftest import IMAGES, timed


def test_prepare_and_compare(lib):
    from app import context, looks
    with timed(f"similar: {IMAGES} images prepared for comparing (their thumbnails made on the way)", 0.04 * IMAGES):
        looks.wake()
        while looks.work(context.settings.thumb_dir, batch=200):
            pass
    ready = {m["id"]: m for m in lib.get("/api/similar/measures")}
    assert all(ready[by]["ready"] == ready[by]["of"] >= IMAGES for by in ("same", "composition")), ready  # every image, also those moved meanwhile
    one = lib.ids(1)[0]
    for by in ("composition", "same"):
        ask = {"like": one, "likeby": by, "likecut": 0, "sort": "similar", "desc": True, "limit": 200}
        with timed(f"similar: by {by}, compared with every image for the first time", 2):
            first = lib.get("/api/images", **ask)
        assert first["total"] >= IMAGES * 0.99 and first["items"][0]["id"] == one  # nothing is closer to an image than itself
        with timed(f"similar: by {by}, the next page", 0.5):
            lib.get("/api/images", **{**ask, "offset": 200})
        with timed(f"similar: by {by}, another closeness (the slider)", 0.5):
            lib.get("/api/images", **{**ask, "likecut": 60})
        with timed(f"similar: by {by}, the filters' counts", 0.5):
            lib.get("/api/facets", like=one, likeby=by, likecut=60)
