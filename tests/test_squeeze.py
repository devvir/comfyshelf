"""app/squeeze.py: a large JSON answer is sent compressed, and not again to a page that holds it."""
import gzip
import json

from fastapi import FastAPI, Response
from fastapi.responses import PlainTextResponse, StreamingResponse
from fastapi.testclient import TestClient

from app.squeeze import KEPT, Squeeze


def _app() -> FastAPI:
    app = FastAPI()
    big = {"nodes": {f"Node{i}": {"input": {"required": {"image": ["IMAGE", {}]}}} for i in range(500)}}

    @app.get("/big")
    def _big(response: Response):
        response.headers["Cache-Control"] = KEPT  # the browser may keep this one
        return big

    @app.get("/library")
    def _library(): return big

    @app.post("/big")
    def _made(): return big

    @app.get("/small")
    def _small(): return {"ok": True}

    @app.get("/text")
    def _text(): return PlainTextResponse("x" * 5000)

    @app.get("/events")
    def _events(): return StreamingResponse(iter([b"data: 1\n\n" * 400]), media_type="text/event-stream")

    @app.middleware("http")  # as the app's own checks: an answer through one of these arrives in pieces
    async def _through(request, call_next): return await call_next(request)
    app.add_middleware(Squeeze)
    return app, big


def test_a_large_json_answer_is_sent_compressed_and_a_small_one_as_it_is():
    app, big = _app()
    with TestClient(app) as c:
        r = c.get("/big")
        assert r.headers["content-encoding"] == "gzip" and r.json() == big
        raw = c.get("/big", headers={"Accept-Encoding": "identity"})
        assert "content-encoding" not in raw.headers and raw.json() == big
        assert int(r.headers["content-length"]) < len(raw.content) / 5
        small = c.get("/small")
        assert "content-encoding" not in small.headers and "etag" not in small.headers and small.json() == {"ok": True}


def test_a_page_that_holds_the_answer_is_told_so_instead_of_sent_it_again():
    app, big = _app()
    with TestClient(app) as c:
        r = c.get("/big")
        mark = r.headers["etag"]
        assert r.headers["cache-control"] == "private, no-cache"
        mine = c.get("/library")  # an answer its route does not let the browser keep: compressed, never marked
        assert mine.headers["content-encoding"] == "gzip" and "etag" not in mine.headers and "cache-control" not in mine.headers
        assert c.get("/library", headers={"If-None-Match": mark}).status_code == 200
        again = c.get("/big", headers={"If-None-Match": mark})
        assert again.status_code == 304 and again.content == b"" and again.headers["etag"] == mark
        assert c.get("/big", headers={"If-None-Match": '"another"'}).status_code == 200
        made = c.post("/big", headers={"If-None-Match": mark})  # a request that does something is always answered
        assert made.status_code == 200 and "etag" not in made.headers and made.json() == big


def test_what_is_not_json_leaves_as_it_was_written():
    app, _ = _app()
    with TestClient(app) as c:
        t = c.get("/text")
        assert "content-encoding" not in t.headers and t.text == "x" * 5000
        e = c.get("/events")
        assert "content-encoding" not in e.headers and e.text.startswith("data: 1\n\n")


def test_the_compressed_answer_is_plain_gzip():
    app, big = _app()
    with TestClient(app) as c:
        with c.stream("GET", "/big") as r:
            assert json.loads(gzip.decompress(b"".join(r.iter_raw()))) == big
