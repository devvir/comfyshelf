"""app/unexpected.py: what a request answers when the server fails in a way nobody foresaw."""
import sqlite3

from app import unexpected


def _raised(make):
    try:
        make()
    except Exception as e:  # noqa: BLE001
        return e


def test_a_busy_database_says_try_again_and_any_other_failure_says_where_the_reason_is(monkeypatch):
    monkeypatch.delenv("RELOAD", raising=False)
    busy = _raised(lambda: (_ for _ in ()).throw(sqlite3.OperationalError("database is locked")))
    assert unexpected.answer(busy) == (503, {"detail": "The library is busy with another change. Try again in a moment."})
    broke = _raised(lambda: unexpected.where(None))  # (ComfyShelf's own code failing: an AttributeError in app/unexpected.py)
    status, body = unexpected.answer(broke)
    assert status == 500 and body == {"detail": "ComfyShelf could not do this. The server's log says why."}  # no inside shown
    # as ./shelf dev: what failed and where, in the answer itself
    monkeypatch.setenv("RELOAD", "1")
    status, body = unexpected.answer(broke)
    assert status == 500 and body["detail"].startswith("ComfyShelf failed. AttributeError: ") and " At app/unexpected.py:" in body["detail"]
    assert body["debug"]["where"][-1].startswith("app/unexpected.py:") and body["debug"]["where"][-1].endswith(" in where")
    assert unexpected.answer(busy)[0] == 503  # busy is busy, in dev too


def test_the_server_answers_a_sentence_for_what_nobody_foresaw(monkeypatch):
    from fastapi.testclient import TestClient

    import app.web as web
    from app import cleanup
    monkeypatch.setattr(cleanup, "found", lambda c, P: (_ for _ in ()).throw(sqlite3.OperationalError("database is locked")))
    with TestClient(web.app, raise_server_exceptions=False) as c:
        r = c.get("/api/cleanup")
        assert r.status_code == 503 and r.json()["detail"].startswith("The library is busy")
        monkeypatch.setattr(cleanup, "found", lambda c, P: 1 / 0)
        r = c.get("/api/cleanup")
        assert r.status_code == 500 and r.json()["detail"] == "ComfyShelf could not do this. The server's log says why."
