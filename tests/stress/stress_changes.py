"""Changes made to many images at once: stars, tags, a collection (their files follow it), the trash and back."""
from tests.stress.conftest import IMAGES, timed

MANY = min(1000, IMAGES // 2)


def test_values_for_a_thousand_images(lib):
    ids = lib.ids(MANY)
    assert len(ids) == MANY
    with timed(f"{MANY} images given stars", 1):
        assert lib.post("/api/images/rate", {"ids": ids, "stars": 4})["rated"] == MANY
        lib.settled()
    with timed("gallery: a page of the starred ones", 0.5):
        assert lib.get("/api/images", limit=200, stars=[4])["total"] == MANY
    with timed(f"{MANY} images given tags of their own", 1):
        lib.put("/api/attributes/tags/values", {"images": ids, "value": ["stress", "keeper"]})
        lib.settled()
    with timed("gallery: a page of the tagged ones", 0.5):
        assert lib.get("/api/images", limit=200, tag=["stress"])["total"] == MANY
    prompts = sorted({i["prompt_hash"] for i in lib.get("/api/images", limit=500, meta="with")["items"] if i["prompt_hash"]})[:40]
    with timed(f"{len(prompts)} prompts given a collection (their images' files move)", 5):
        lib.put("/api/attributes/collection/values", {"prompts": prompts, "value": "stress/set"})
        lib.settled()
        lib.wait()
    with timed("gallery: a page of that collection", 0.5):
        there = lib.get("/api/images", limit=200, coll=["stress/set"])
    assert len(prompts) <= there["total"] < IMAGES and all("stress/set" in i["path"] for i in there["items"])  # the files are where the collection says
    with timed("filters: the counts after all of that", 0.5):
        lib.get("/api/facets")


def test_trash_and_back(lib):
    page = lib.get("/api/images", limit=min(500, IMAGES // 4), offset=IMAGES // 3)["items"]
    items = [{"id": i["id"], "v": i["v"]} for i in page]
    with timed(f"{len(items)} images to the trash", 5):
        r = lib.post("/api/images/delete", {"items": items})
        lib.settled()
    assert r["trashed"] == len(items), r
    with timed("gallery: the trash", 0.5):
        assert lib.get("/api/images", limit=200, meta="trash")["total"] >= len(items)
    with timed(f"{len(items)} images back from the trash", 5):
        lib.post("/api/images/restore", {"ids": [i["id"] for i in items]})
        lib.settled()


def test_scan_again(lib):
    """Nothing new on disk: the scan that runs every few minutes."""
    with timed("scan: again, nothing changed", 5):
        lib.post("/api/jobs/scan")
        lib.wait()
