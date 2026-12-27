"""app/sounds.py: a sound file given to a task is kept by ComfyShelf, per space, under its content's hash."""
import os
import time

from fastapi.testclient import TestClient

from app import context, sounds, users


def test_a_sound_is_kept_by_its_content_and_what_is_not_a_sound_is_refused_saying_why():
    from app import web
    with TestClient(web.app) as c:
        r = c.post("/api/sounds", params={"name": "C:\\songs\\My song.MP3"}, content=b"ID3 a song of this test")
        assert r.status_code == 200, r.text
        kept = r.json()
        assert kept["label"] == "My song.MP3" and kept["id"].endswith(".mp3") and len(kept["id"]) == 20
        f = sounds.path(context.settings, users.profile_id(), kept["id"])
        assert f is not None and f.read_bytes() == b"ID3 a song of this test"
        assert sounds.upload_name(kept["id"]) == f"shelf-sound-{kept['id']}"
        r = c.post("/api/sounds", params={"name": "notes.txt"}, content=b"x")
        assert r.status_code == 400 and r.json()["detail"].startswith("This is not a sound file ComfyShelf takes.")
        assert c.post("/api/sounds", params={"name": "empty.wav"}, content=b"").status_code == 400
        for bad in ("../../etc/passwd", "0123456789abcdef.mp3", "", kept["id"] + "/.."):  # only a kept sound's own name
            assert sounds.path(context.settings, users.profile_id(), bad) is None
        # one not given to a task for a month goes when another is kept; one used since stays
        old = time.time() - (sounds.KEPT_DAYS + 1) * 86400
        os.utime(f, (old, old))
        other = c.post("/api/sounds", params={"name": "voice.wav"}, content=b"RIFF a voice").json()["id"]
        assert not f.exists() and sounds.path(context.settings, users.profile_id(), other) is not None
        sounds.path(context.settings, users.profile_id(), other).unlink()
