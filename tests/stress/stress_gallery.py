"""The gallery over a large library: a page however it is sorted, filtered, grouped or laid out in rows, the counts
beside the filters, and the lists the tools show. Each is what one click costs: half a second at most."""
from tests.stress.conftest import IMAGES, timed


def test_pages(lib):
    with timed("gallery: first page, newest first", 0.5):
        first = lib.get("/api/images", limit=200)
    assert first["total"] >= IMAGES and len(first["items"]) == 200
    with timed("gallery: a page's 200 thumbnails, each made as it is first asked for", 10):
        for i in first["items"]:
            assert lib.client.get(f"/thumb/{i['id']}", params={"v": i["v"]}).status_code == 200
    with timed("gallery: the same 200 thumbnails again", 1.5):
        for i in first["items"]:
            lib.client.get(f"/thumb/{i['id']}", params={"v": i["v"]})
    with timed("gallery: a page from the middle", 0.5):
        lib.get("/api/images", limit=200, offset=IMAGES // 2)
    for sort in ("made", "prompt", "model", "seed", "cfg", "steps", "dimensions", "collection"):
        with timed(f"gallery: a page sorted by {sort}", 0.5):
            lib.get("/api/images", limit=200, sort=sort)
    with timed("gallery: every image's id for a batch", 0.5):
        lib.get("/api/images/ids")


def test_filters(lib):
    facets = None
    with timed("filters: the counts beside them", 0.5):
        facets = lib.get("/api/facets")
    one = lib.get("/api/images", limit=1, meta="with")["items"][0]
    for name, params in (("a model", {"model": [one["model"]]}), ("a prompt", {"prompt": [one["prompt_hash"]]}), ("no LoRA", {"lora": ["(none)"]}),
                         ("words in the prompt", {"q": "harbor umbrella"}), ("a CFG and steps", {"cfg": [1.4], "steps": [8]})):
        with timed(f"filters: a page for {name}", 0.5):
            got = lib.get("/api/images", limit=200, **params)
        assert 0 < got["total"] < IMAGES, name  # it narrowed: the filter was read
        with timed(f"filters: the counts with {name} picked", 0.5):
            lib.get("/api/facets", **params)
    assert facets["counts"]["total"] >= IMAGES


def test_rows_by_prompt(lib):
    """The Matrix: whole rows by prompt, ranked and paged by the server; with similar prompts shown as one."""
    rows = {"rows": "prompt", "min_rows": 20, "min_images": 200}
    with timed("matrix: a page of rows by prompt", 0.5):
        apart = lib.get("/api/images", **rows)
    with timed("matrix: rows by prompt and model", 0.5):
        lib.get("/api/images", **{**rows, "rows": "prompt,model"})
    try:
        lib.put("/api/prefs", {"key": "gallery.prompts.similar", "value": 3})
        with timed("similar prompts: grouped for the first time, and a page of rows", 2):
            near = lib.get("/api/images", **rows)
        with timed("similar prompts: a page of rows after that", 0.5):
            lib.get("/api/images", **rows)
        with timed("similar prompts: a plain page of cards", 0.5):
            cards = lib.get("/api/images", limit=200)
        assert any(i["prompt_group"] for i in near["items"] + cards["items"])  # the library has prompts a character apart
        assert len({i["row"] for i in near["items"]}) >= 1 and apart["items"]
    finally:
        lib.put("/api/prefs", {"key": "gallery.prompts.similar", "value": None})


def test_lists(lib):
    with timed("tools: the prompts list", 0.5):
        prompts = lib.get("/api/prompts")
    assert len(prompts) >= IMAGES // 15
    with timed("tools: the models list", 0.5):
        lib.get("/api/models")
    with timed("prompt navigator", 0.5):
        lib.get("/api/prompt-nav")
    with timed("collections and tags to pick from", 0.5):
        lib.get("/api/labels")
