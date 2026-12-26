"""A damaged picture: read as any unreadable file, wherever the damage shows, and in nobody's way (app/media.py: opened)."""
from __future__ import annotations

import io

import pytest
from PIL import Image

from app import media


def _broken(tmp_path):
    """A PNG whose beginning is right, and whose picture stops being a PNG half way: Pillow says so only when it is decoded."""
    import random
    im, buf = Image.frombytes("RGB", (300, 300), random.Random(1).randbytes(270_000)), io.BytesIO()
    im.save(buf, "PNG")
    data = buf.getvalue()
    at = data.rindex(b"IDAT")
    f = tmp_path / "broken.png"
    f.write_bytes(data[:at - 1] + b"\x00\x00IDA" + data[at + 4:])
    return f


def test_the_damage_is_an_oserror_wherever_it_shows(tmp_path):
    f = _broken(tmp_path)
    with pytest.raises(OSError, match="broken.png"):
        with media.opened(f) as im:
            im.convert("RGB")
    with pytest.raises(OSError):
        with media.picture(f) as im:
            im.thumbnail((50, 50))


def test_one_damaged_picture_does_not_stop_the_scores_of_the_others(tmp_path):
    from app import scores
    good = tmp_path / "good.png"
    Image.new("RGB", (20, 20)).save(good)
    import sqlite3
    c = sqlite3.connect(tmp_path / "x.db")
    c.row_factory = sqlite3.Row
    c.executescript("CREATE TABLE images (sha256, path, positive, missing, made_at); CREATE TABLE scores (sha256 PRIMARY KEY, model, aesthetic, match, emb, at);")
    from app.states import IMG
    c.executemany("INSERT INTO images VALUES (?,?,?,?,?)", [("b", str(_broken(tmp_path)), "", IMG.PRESENT, 2), ("g", str(good), "", IMG.PRESENT, 1)])

    class Scorer:
        def score(self, images, prompts):
            return [(5.0, None, b"") for _ in images]
    assert scores.score_batch(c, Scorer()) == 2 and scores.score_batch(c, Scorer()) == 0  # none is tried again and again
    assert {r["sha256"]: r["aesthetic"] for r in c.execute("SELECT * FROM scores")} == {"b": None, "g": 5.0}
