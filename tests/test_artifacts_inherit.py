"""A result's artifacts are what its job loaded, each with the way to it (artifacts.keep_input): New task made again
from a video brings what that video was made from, never the video it was opened from."""
from pathlib import Path
from types import SimpleNamespace

from app import artifacts, db


def _setup(tmp_path):
    db.release()
    db.init(tmp_path / "t.sqlite")
    out = tmp_path / "out"
    (out / ".artifacts").mkdir(parents=True)
    return db.connect(), SimpleNamespace(scan_dirs=[out]), out


def _art(c, out, job, kind, label, name, ord_):
    p = out / ".artifacts" / job / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(name.encode())
    c.execute("INSERT INTO artifacts (job, kind, label, ord, path, sha256, profile) VALUES (?, ?, ?, ?, ?, ?, 0)", (job, kind, label, ord_, str(p), name))
    return str(p)


def _list(c, job):
    return [(r["label"], r["kind"], r["path"].rsplit("/", 1)[-1]) for r in c.execute("SELECT * FROM artifacts WHERE job = ? ORDER BY ord, id", (job,))]


def test_a_picture_brings_its_own_artifacts_before_it(tmp_path):
    c, settings, out = _setup(tmp_path)
    _art(c, out, "enh", "original", "Original", "orig.png", 1)  # the picture was enhanced: its original
    pic = out / "pic.png"
    pic.write_bytes(b"p")
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path, job) VALUES ('pp', 1, 1, ?, 'enh')", (str(pic),))
    assert artifacts.keep_input(c, settings, "vid", str(pic), 0)
    assert _list(c, "vid") == [("Original", "original", "orig.png"), ("Started from", "input", "input-pp.png")]
    assert not artifacts.keep_input(c, settings, "vid", str(pic), 0)  # once


def test_a_video_before_an_extension_brings_the_way_to_it_and_not_what_came_after(tmp_path):
    c, settings, out = _setup(tmp_path)
    _art(c, out, "ext", "input", "Started from", "start.png", 1)
    before = _art(c, out, "ext", "extended", "Before extending", "v1.mp4", 2)
    _art(c, out, "ext", "step", "Before upscale", "after.png", 3)  # made on the way of the extension itself: not the new one's
    assert artifacts.keep_input(c, settings, "again", before, 0)
    assert _list(c, "again") == [("Started from", "input", "start.png"), ("Before extending", "extended", "v1.mp4")]
    assert not artifacts.keep_input(c, settings, "again", before, 0)


def test_a_file_uploaded_for_the_job_is_what_it_started_from(tmp_path):
    """A photograph loaded on the canvas (Load Image) is not the library's: the job's result keeps it all the same."""
    c, settings, out = _setup(tmp_path)
    graph = {"1": {"class_type": "LoadImage", "inputs": {"image": "holiday.jpg [input]"}},
             "2": {"class_type": "LoadImage", "inputs": {"image": "someone elses.png"}},
             "3": {"class_type": "KSampler", "inputs": {"seed": 4, "sampler_name": "euler", "image": ["1", 0]}},
             "4": {"class_type": "LoadAudio", "inputs": {"audio": "voice.mp3"}}}
    mine = {"holiday.jpg", "voice.mp3", "unused.png"}
    assert artifacts.uploads_of(graph, mine) == ["holiday.jpg", "voice.mp3"]   # this space's files, whatever node loads them
    _art(c, out, "job", "step", "Before upscale", "step.png", 1)
    assert artifacts.keep_upload(c, settings, "job", "holiday.jpg", b"a photograph", 0)
    assert _list(c, "job")[0][:2] == ("Started from", "input") and _list(c, "job")[1][0] == "Before upscale"  # first: what it started from
    kept = c.execute("SELECT path, sha256 FROM artifacts WHERE job = 'job' AND kind = 'input'").fetchone()
    assert open(kept["path"], "rb").read() == b"a photograph" and kept["path"].endswith(f"input-{kept['sha256'][:16]}.jpg")
    assert not artifacts.keep_upload(c, settings, "job", "holiday.jpg", b"a photograph", 0)   # once
    assert not artifacts.keep_upload(c, settings, "job", "voice.mp3", b"a voice", 0)          # a sound: nothing to show it as
    assert not artifacts.keep_upload(c, settings, "job", "empty.png", b"", 0)
    # the library has the same file: that one is kept, as a library file is (its path, and the way to it)
    pic = out / "pic.png"
    pic.write_bytes(b"in the library")
    import hashlib
    c.execute("INSERT INTO images (path, sha256, profile, missing, size, mtime_ns) VALUES (?, ?, 0, 0, 0, 0)", (str(pic), hashlib.sha256(b"in the library").hexdigest()))
    assert artifacts.keep_upload(c, settings, "other", "copy.png", b"in the library", 0)
    assert c.execute("SELECT source_path FROM artifacts WHERE job = 'other'").fetchone()[0] == str(pic)


def test_a_job_in_line_shows_what_it_is_made_from_as_its_result_will(tmp_path):
    """Nothing is stored for it: the list is read from what the job was sent with, and is the one its result keeps."""
    import json
    c, settings, out = _setup(tmp_path)
    _art(c, out, "enh", "original", "Before face", "orig.png", 1)
    pic, other = out / "pic.png", out / "other.png"
    for i, p in enumerate((pic, other), 5):
        p.write_bytes(p.name.encode())
        c.execute("INSERT INTO images (id, sha256, size, mtime_ns, path, job) VALUES (?, ?, 1, 1, ?, ?)", (i, p.name, str(p), "enh" if p is pic else None))

    def job(name, kind=None, source=None, artifact=None, what=None, inputs=None):
        c.execute("INSERT INTO queue (id, position, state, graph, created_at, profile, inputs) VALUES (?, 1, 'pending', '{}', 1, 0, ?)", (name, json.dumps(inputs) if inputs else None))
        if kind:
            c.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, source_artifact, created, kind, what) VALUES (?, 'x', ?, ?, 1, ?, ?)", (name, source, artifact, kind, what))
        return [(label, r["path"].rsplit("/", 1)[-1]) for _what, r, label in artifacts.ahead(c, name)]

    assert job("a", "enhance", 5, what="Textures") == [("Before face", "orig.png"), ("Before textures", "pic.png")]
    assert job("b", "extend", 5, inputs=[[str(pic), "pic.png"]]) == [("Before face", "orig.png"), ("Before extending", "pic.png")]  # once
    assert job("c", "task", 6, inputs=[[str(pic), "pic.png"]]) == [("Before face", "orig.png"), ("Started from", "pic.png")]  # not the image New task was opened from
    assert job("d", "task", 6) == []
    before = c.execute("SELECT id FROM artifacts WHERE job = 'enh'").fetchone()[0]
    assert job("e", "apply", 5, before, "Restore") == [("Before face", "orig.png")]  # made again from the file before
    assert c.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0] == 1
    # and the result, once here, keeps the same
    artifacts.keep_original(c, settings, 5, "a", "original", artifacts.before("enhance", "Textures"), stay=True)
    assert [label for label, _kind, _name in _list(c, "a")] == ["Before face", "Before textures"]
    assert [label for _what, _r, label in artifacts.ahead(c, "a")] == ["Before face", "Before textures"]  # nor twice, while both are there


def test_an_artifact_put_in_the_gallery_is_an_image_of_its_own_and_stays_an_artifact(tmp_path):
    from PIL import Image

    from app import hashes
    from app.attributes.filtering import Filter
    c, settings, out = _setup(tmp_path)
    settings.need_output = lambda: None
    p = out / ".artifacts" / "vid" / "input-1.png"
    p.parent.mkdir(parents=True)
    Image.new("RGB", (8, 8), "red").save(p)
    sha = hashes.of_file(p)
    c.execute("INSERT INTO artifacts (job, kind, label, ord, path, sha256, profile, source_path) VALUES ('vid', 'input', 'Started from', 1, ?, ?, 0, ?)", (str(p), sha, str(out / "gone.png")))
    result = c.execute("INSERT INTO images (sha256, size, mtime_ns, path, job) VALUES ('v', 1, 1, '/x/v.mp4', 'vid')").lastrowid
    aid = c.execute("SELECT id FROM artifacts").fetchone()[0]

    def found(q):
        w, a = Filter(q=q, extra={"kind": "all"}).where()
        return [r[0] for r in c.execute(f"SELECT id FROM images WHERE {w} ORDER BY id", a)]

    assert artifacts.in_gallery(c, sha, 0) is None and found(sha) == [result]  # what was made from it is found by its hash
    iid = artifacts.to_gallery(c, settings, aid)
    assert (out / "gone.png").is_file() and p.is_file()  # where its source was; the artifact stays
    assert artifacts.in_gallery(c, sha, 0) == iid == artifacts.to_gallery(c, settings, aid)  # once
    assert found(sha) == found(sha[:8]) == [result, iid]


def test_a_sound_the_task_was_given_is_kept_after_the_picture_to_be_heard(tmp_path):
    c, settings, out = _setup(tmp_path)
    pic, song = out / "pic.png", tmp_path / "sounds" / "0" / "0123456789abcdef.mp3"
    pic.write_bytes(b"p")
    song.parent.mkdir(parents=True)
    song.write_bytes(b"ID3 a song")
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path) VALUES ('pp', 1, 1, ?)", (str(pic),))
    assert artifacts.keep_input(c, settings, "vid", str(song), 0) and artifacts.keep_input(c, settings, "vid", str(pic), 0)
    got = _list(c, "vid")
    assert [(label, kind) for label, kind, _ in got] == [("Started from", "input"), ("Sound", "input")]  # the picture first, whichever came first
    assert got[1][2].startswith("sound-") and got[1][2].endswith(".mp3") and artifacts.is_sound(got[1][2])
    assert not artifacts.keep_input(c, settings, "vid", str(song), 0)  # once
    song.unlink()  # the sound removed from where it was kept: the video's own stays
    kept = c.execute("SELECT path FROM artifacts WHERE job = 'vid' AND label = 'Sound'").fetchone()["path"]
    assert open(kept, "rb").read() == b"ID3 a song"


def _two_extensions(tmp_path, keeps):
    """One video in the gallery, and two extensions of it queued (a, b); keeps: which asked to keep the original."""
    c, settings, out = _setup(tmp_path)
    vid = out / "clip.mp4"
    vid.write_bytes(b"video")
    iid = c.execute("INSERT INTO images (sha256, size, mtime_ns, path) VALUES ('vv', 5, 1, ?)", (str(vid),)).lastrowid
    for n, job in enumerate("ab"):
        c.execute("INSERT INTO queue (id, position, state, graph) VALUES (?, ?, 'waiting', '{}')", (job, n))
        c.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, kind, keep_source) VALUES (?, 's', ?, 'extend', ?)", (job, iid, int(job in keeps)))
    return c, settings, vid, iid


def _finish(c, settings, iid, job):
    stay = bool(c.execute("SELECT keep_source FROM submissions WHERE prompt_id = ?", (job,)).fetchone()[0])  # (as the listener reads it)
    artifacts.keep_original(c, settings, iid, job, "extended", "Before extending", artifacts.EXTENDING, stay=stay)
    c.execute("UPDATE queue SET state = 'done' WHERE id = ?", (job,))


def test_two_extensions_of_one_video_the_video_stays_until_the_last_finishes_then_leaves(tmp_path):
    c, settings, vid, iid = _two_extensions(tmp_path, keeps="")
    _finish(c, settings, iid, "a")
    assert vid.is_file() and c.execute("SELECT 1 FROM images WHERE id = ?", (iid,)).fetchone()  # b has yet to load it
    assert [x[:2] for x in _list(c, "a")] == [x[:2] for x in _list(c, "b")] == [("Before extending", "extended")]
    _finish(c, settings, iid, "b")
    assert not vid.exists() and not c.execute("SELECT 1 FROM images WHERE id = ?", (iid,)).fetchone()  # none asked to keep it
    assert all(Path(r["path"]).read_bytes() == b"video" for r in c.execute("SELECT path FROM artifacts"))  # each still has it


def test_two_extensions_of_one_video_it_is_kept_if_either_asked_whichever_finishes_first(tmp_path):
    for keeps, order in (("a", "ab"), ("a", "ba"), ("b", "ab")):
        (tmp_path / (keeps + order)).mkdir()
        c, settings, vid, iid = _two_extensions(tmp_path / (keeps + order), keeps)
        for job in order:
            _finish(c, settings, iid, job)
        assert vid.is_file() and c.execute("SELECT 1 FROM images WHERE id = ?", (iid,)).fetchone(), (keeps, order)
        assert len(_list(c, "a")) == len(_list(c, "b")) == 1
