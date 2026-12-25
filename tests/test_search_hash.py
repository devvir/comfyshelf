"""The gallery's search box takes a hash: a file's own (whole, or its start), or its prompt's."""
import time

import pytest

from app import db
from app.attributes.filtering import Filter

FILE, PROMPT = "ab12cd34" + "0" * 56, "facade00" + "1" * 56


@pytest.fixture
def c(tmp_path):
    db._local.__dict__.clear()
    db.init(tmp_path / 't.sqlite')
    c = db.connect()
    c.execute("INSERT INTO images(sha256, size, mtime_ns, path, prompt_hash, positive, made_at, profile) VALUES (?,1,1,'/x/one.mp4',?,'a door',?,0)", (FILE, "9" * 64, time.time()))
    c.execute("INSERT INTO images(sha256, size, mtime_ns, path, prompt_hash, positive, made_at, profile) VALUES (?,1,1,'/x/two.png',?,'a street',?,0)", ("7" * 64, PROMPT, time.time()))
    c.execute("INSERT INTO images(sha256, size, mtime_ns, path, prompt_hash, positive, made_at, profile) VALUES (?,1,1,'/x/three.png',?,'the facade of a house',?,0)", ("6" * 64, "5" * 64, time.time()))
    return c


def found(c, q):
    w, a = Filter(q=q, extra={"kind": "all"}).where()
    return {r[0].rsplit("/", 1)[1] for r in c.execute(f"SELECT path FROM images WHERE {w}", a)}


def test_a_file_is_found_by_its_hash(c):
    for q in (FILE, FILE[:16], FILE[:16] + "…", "#" + FILE[:8], FILE[:6].upper()):
        assert found(c, q) == {"one.mp4"}, q


def test_a_prompt_hash_finds_its_images_and_a_word_of_hex_letters_is_a_word_too(c):
    assert found(c, "#facade") == {"two.png"}
    assert found(c, "facade") == {"two.png", "three.png"}
    assert found(c, PROMPT) == {"two.png"}
