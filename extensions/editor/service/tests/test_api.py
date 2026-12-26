"""The whole editor as a host sees it: built from its settings, over HTTP, with real renders."""
import time

import pytest
from fastapi.testclient import TestClient
from media import make, needs_tools

from reel.domain import effects
from reel.main import app_from_env

pytestmark = needs_tools


@pytest.fixture(scope="module")
def setup(tmp_path_factory):
    library = tmp_path_factory.mktemp("library")
    names = make(library)
    env = {"REEL_DATA": str(tmp_path_factory.mktemp("data")), "REEL_FOLDERS": f"lib={library}", "REEL_DELIVER": "lib/edits",
           "REEL_TOKEN": "secret", "REEL_CACHE_GB": "0.1"}
    client = TestClient(app_from_env(env), headers={"Authorization": "Bearer secret"})
    return client, {k: f"lib:{v.rsplit('/', 1)[1]}" for k, v in names.items()}, library


def wait(client, job):
    for _ in range(600):
        j = client.get(f"/v1/jobs/{job['id']}").json()
        if j["state"] not in ("waiting", "running"):
            return j
        time.sleep(0.05)
    raise AssertionError("the job did not finish")


def test_without_the_token_nothing_answers(setup):
    client, _, _ = setup
    assert TestClient(client.app).get("/v1/projects").status_code == 401


def test_a_merge_edited_previewed_and_exported(setup):
    client, media, library = setup
    v = client.post("/v1/projects", json={"name": "Trip", "sources": [media["ramp"], media["gray"]]}).json()
    pid, rev = v["project"]["id"], v["revision"]
    track = v["project"]["tracks"][0]
    first, second = (c["id"] for c in track["clips"])
    v = client.post(f"/v1/projects/{pid}/edits", json={"revision": rev, "edits": [
        {"edit": "add_transition", "left": first, "right": second, "length": 15},
        {"edit": "add_effect", "clip": second, "kind": "color", "params": {"saturation": 0}}]}).json()
    assert v["duration"] == 225 and v["undo"] == "Add transition"
    stale = client.post(f"/v1/projects/{pid}/edits", json={"revision": rev, "edits": [{"edit": "rename", "to": "x"}]})
    assert stale.status_code == 409 and stale.json()["current"]["revision"] == v["revision"]
    bad = client.post(f"/v1/projects/{pid}/edits", json={"edits": [{"edit": "split", "clip": first, "at": 0}]})
    assert bad.status_code == 422 and "inside it" in bad.json()["detail"]

    playlist = client.get(f"/v1/projects/{pid}/preview.m3u8?width=32").text
    sections = [line for line in playlist.splitlines() if line.startswith("sections/")]
    assert len(sections) == 4
    seg = client.get(f"/v1/projects/{pid}/{sections[3]}")
    assert seg.status_code == 200 and seg.headers["content-type"] == "video/mp2t" and seg.content[:1] == b"G"
    frame = client.get(f"/v1/projects/{pid}/frames/100.jpg?width=32")
    assert frame.content[:2] == b"\xff\xd8"
    saved = client.post(f"/v1/projects/{pid}/frames", json={"at": 100}).json()["media"]
    assert saved.startswith("lib:edits/Trip") and saved.endswith(".png")
    png = library / "edits" / saved.split("/", 1)[1]
    assert png.read_bytes()[:4] == b"\x89PNG" and client.get("/v1/media/facts", params={"id": saved}).json()["width"] == 64

    done = wait(client, client.post(f"/v1/projects/{pid}/export", json={"name": "Trip cut"}).json())
    assert done["state"] == "done" and done["result"] == "lib:edits/Trip cut.mp4" and (library / "edits" / "Trip cut.mp4").stat().st_size > 0
    assert client.get("/v1/media/facts", params={"id": done["result"]}).json()["kind"] == "video"


def test_shots_media_and_missing_things(setup):
    client, media, _ = setup
    v = client.post("/v1/projects", json={"name": "Shots", "sources": [media["shots"]]}).json()
    pid, clip = v["project"]["id"], v["project"]["tracks"][0]["clips"][0]["id"]
    found = wait(client, client.post(f"/v1/projects/{pid}/shots", json={"clip": clip}).json())
    assert found["result"] == [30, 60]
    v = client.post(f"/v1/projects/{pid}/edits", json={"edits": [{"edit": "split_many", "clip": clip, "at": found["result"]}]}).json()
    assert len(v["project"]["tracks"][0]["clips"]) == 3
    assert client.get("/v1/media/still", params={"id": media["ramp"], "at": "1", "width": 32}).content[:2] == b"\xff\xd8"
    assert len(client.get("/v1/media/peaks", params={"id": media["ramp"], "per_second": 5}).json()) >= 19
    assert client.get("/v1/media/facts", params={"id": "lib:../../etc/passwd"}).status_code == 404
    assert client.get("/v1/projects/nope").status_code == 404
    assert client.post("/v1/projects", json={"sources": ["lib:missing.mp4"]}).status_code == 404
    caps = client.get("/v1/capabilities").json()
    assert {e["name"] for e in caps["effects"]} == set(effects.KINDS)  # the renderer does every effect the domain knows


def test_the_space_header_keeps_spaces_apart_over_http(setup):
    client, media, _ = setup
    alice = {"X-Reel-Space": "alice"}
    pid = client.post("/v1/projects", json={"name": "Hers", "sources": [media["ramp"]]}, headers=alice).json()["project"]["id"]
    assert [p["id"] for p in client.get("/v1/projects", headers=alice).json()] == [pid]
    assert pid not in [p["id"] for p in client.get("/v1/projects").json()]
    assert client.get(f"/v1/projects/{pid}").status_code == 404
    assert client.get(f"/v1/projects/{pid}", headers={"X-Reel-Space": "bob"}).status_code == 404


def test_music_is_brought_listened_to_used_and_forgotten(setup):
    client, _, library = setup
    data = next(p for p in library.iterdir() if p.suffix in (".wav", ".mp3", ".m4a", ".flac")).read_bytes()
    bring = lambda name, body, space="7": client.post("/v1/sounds", params={"name": name}, content=body, headers={"X-Reel-Space": space, "Content-Type": "audio/wav"})  # noqa: E731
    assert bring("notes.wav", b"not a sound").json()["detail"] == "This file is not a sound that can be played."
    one, two = bring("../My song (1).wav", data).json(), bring("My song (1).wav", data).json()
    assert (one["media"], two["name"]) == ("sounds:7/My song (1).wav", "My song (1) 2.wav") and one["facts"]["has_audio"]
    here = {"X-Reel-Space": "7"}
    assert [s["name"] for s in client.get("/v1/sounds", headers=here).json()] == ["My song (1) 2.wav", "My song (1).wav"] and client.get("/v1/sounds").json() == []
    assert client.get("/v1/sounds/file", params={"id": one["media"]}, headers=here).content == data
    assert client.get("/v1/sounds/file", params={"id": one["media"]}).status_code == 404  # another space's
    v = client.post("/v1/projects", json={"name": "Trip", "sources": [one["media"]]}, headers=here).json()
    assert [c["media"] for c in v["project"]["tracks"][1]["clips"]] == [one["media"]]
    forget = lambda media: client.delete("/v1/sounds", params={"id": media}, headers=here)  # noqa: E731
    assert forget(one["media"]).json()["detail"] == "This sound is used in Trip." and forget(two["media"]).status_code == 204
    client.delete(f"/v1/projects/{v['project']['id']}", headers=here)
    assert forget(one["media"]).status_code == 204 and forget(one["media"]).status_code == 404
