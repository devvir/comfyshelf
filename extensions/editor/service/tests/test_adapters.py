"""The adapters against the real tools: renders are checked frame by frame."""
import json
import subprocess
from fractions import Fraction

import pytest
from conftest import Counter
from media import brightness, frames, frames_shown, make, needs_tools

from reel.adapters.disk_cache import DiskCache
from reel.adapters.ffmpeg import FFmpegStills, FFprobe
from reel.adapters.folders import FolderMedia
from reel.adapters.mlt.render import MeltRenderer
from reel.adapters.shots import SceneDetectShots
from reel.adapters.sqlite_projects import SqliteProjects
from reel.domain import codec
from reel.domain.history import Document
from reel.domain.model import Project, Track
from reel.ports import Cancelled, Target

pytestmark = needs_tools


class Never:
    cancelled = False


@pytest.fixture(scope="module")
def m(tmp_path_factory):
    return make(tmp_path_factory.mktemp("media"))


@pytest.fixture(scope="module")
def probe():
    return FFprobe()


def project(m, probe, edits, rate=Fraction(30), size=(64, 48)):
    p = Project("p", "t", size[0], size[1], rate, (Track("v1", "video"), Track("a1", "audio")))
    data = [{**e, "facts": codec.encode(probe.probe(m[e["media"]]))} if "media" in e and "facts" not in e else e for e in edits]
    return Document(p).apply([codec.edit_from_data(e) for e in data], Counter()).project


def render(tmp_path, m, p, **target):
    out = str(tmp_path / f"out.{target.get('container', 'mp4')}")
    r = MeltRenderer(str(tmp_path / "work"), final={"vcodec": "libx264", "crf": "0", "pix_fmt": "yuv420p", "acodec": "aac"})
    seen = []
    r.render(p, lambda media: m.get(media, media), Target(out, **target), seen.append, Never())
    assert seen[-1] == 1.0
    return out


def ramp(**k):
    return {"edit": "insert", "track": "v1", "media": "ramp", "id": "C", **k}


def test_the_prober_tells_video_sound_and_pictures_apart(m, probe):
    v = probe.probe(m["ramp"])
    assert (v.kind, v.rate, v.width, v.height, v.has_audio) == ("video", 30, 64, 48, True) and abs(v.duration - 4) < Fraction(1, 10)
    assert probe.probe(m["tall"]).has_audio is False
    t = probe.probe(m["tone"])
    assert (t.kind, t.has_audio, t.has_video) == ("audio", True, False)
    pic = probe.probe(m["picture"])
    assert (pic.kind, pic.duration, pic.width) == ("image", None, 40)
    with pytest.raises(ValueError):
        probe.probe(m["ramp"] + ".missing")


@pytest.mark.parametrize("edits,shown", [
    ([ramp(length=30, source_in="1")], list(range(30, 60))),
    ([ramp(length=30, source_in="1"), {"edit": "speed", "clip": "C", "speed": "2"}], list(range(30, 60, 2))),
    ([ramp(length=30, source_in="1"), {"edit": "reverse", "clip": "C"}], list(range(59, 29, -1))),
    ([ramp(length=4, source_in="1"), {"edit": "speed", "clip": "C", "speed": "1/2"}], [30, 31, 31, 32, 32, 33, 33, 34]),
    ([ramp(length=30, source_in="1"), {"edit": "split", "clip": "C", "at": 10, "id": "D"}, {"edit": "reverse", "clip": "D"}],
     list(range(30, 40)) + list(range(59, 39, -1))),
])
def test_every_frame_shows_the_source_frame_the_edit_says(tmp_path, m, probe, edits, shown):
    assert frames_shown(render(tmp_path, m, project(m, probe, edits)), m["ramp"]) == shown


def test_fades_follow_each_part_of_a_split_clip(tmp_path, m, probe):
    p = project(m, probe, [{"edit": "insert", "track": "v1", "media": "gray", "id": "G", "length": 30},
                           {"edit": "add_effect", "clip": "G", "kind": "fade", "params": {"fade_in": 0.5, "fade_out": 0.2}},
                           {"edit": "split", "clip": "G", "at": 10}])
    b = [round(x) for x in brightness(render(tmp_path, m, p))]
    assert b[0] < 5 and b[0] < b[5] < b[9] < 200 and b[10:24] == [200] * 14 and b[29] < 5  # the first part fades in over all of its 10 frames
    assert b[24] == 200 and b[25] > b[26] > b[27] > b[28]                      # the second fades out at its own end


def test_a_dissolve_blends_from_one_clip_to_the_next(tmp_path, m, probe):
    p = project(m, probe, [ramp(length=30), {"edit": "insert", "track": "v1", "media": "gray", "id": "G", "length": 30},
                           {"edit": "add_transition", "left": "C", "right": "G", "length": 10}])
    b = brightness(render(tmp_path, m, p))
    assert len(b) == 50 and all(b[i] < b[i + 1] for i in range(19, 29)) and abs(b[40] - b[49]) < 1


def test_a_narrow_source_is_centred_between_black_bars(tmp_path, m, probe):
    out = render(tmp_path, m, project(m, probe, [{"edit": "insert", "track": "v1", "media": "tall", "length": 3}]))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-frames:v", "1", "-vf", "format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    row = [raw[24 * 64 + x] for x in range(64)]
    assert max(row[:16]) < 20 and min(row[24:40]) > 235 and max(row[-16:]) < 20


def test_a_section_starts_where_it_belongs_and_a_frame_is_a_picture(tmp_path, m, probe):
    p = project(m, probe, [ramp(length=120)])
    out = render(tmp_path, m, p, quality="preview", start=60, end=120, width=32, container="ts", offset=Fraction(2))
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", out],
                                     capture_output=True, check=True).stdout)
    assert abs(float(info["format"]["start_time"]) - 2) < 0.05 and info["streams"][0]["width"] == 32
    r = MeltRenderer(str(tmp_path / "work"))
    r.frame(p, lambda media: m[media], 45, 32, str(tmp_path / "f.jpg"))
    assert (tmp_path / "f.jpg").read_bytes()[:2] == b"\xff\xd8"


def test_a_render_can_be_cancelled_and_leaves_nothing_behind(tmp_path, m, probe):
    class Soon:
        calls = 0

        @property
        def cancelled(self):
            self.calls += 1
            return self.calls > 2
    p = project(m, probe, [ramp()])
    with pytest.raises(Cancelled):
        MeltRenderer(str(tmp_path / "work")).render(p, lambda media: m[media], Target(str(tmp_path / "c.mp4")), lambda f: None, Soon())
    assert not (tmp_path / "c.mp4").exists()


def test_stills_and_sound_shapes(tmp_path, m):
    s = FFmpegStills()
    s.still(m["ramp"], Fraction(1), 32, str(tmp_path / "s.jpg"))
    assert (tmp_path / "s.jpg").read_bytes()[:2] == b"\xff\xd8"
    # at the very end of the source, and past it, there is no frame to seek to: the last one is shown
    for at in (Fraction(4), Fraction(5)):
        s.still(m["ramp"], at, 32, str(tmp_path / "end.jpg"))
        last = frames(str(tmp_path / "end.jpg"), 32, 24)[0].mean()
        assert last > 150, at  # the ramp's last frames are its brightest
    peaks = s.peaks(m["tone"], 10)
    assert 29 <= len(peaks) <= 31 and min(peaks[2:-2]) > 0.1  # ffmpeg's test tone is at 1/8 of full scale


def test_shots_are_found_where_the_picture_changes(m):
    cuts = SceneDetectShots().shots(m["shots"], Fraction(0), Fraction(3), 0.5, lambda f: None, Never())
    assert [round(float(c), 1) for c in cuts] == [1.0, 2.0]
    assert [round(float(c), 1) for c in SceneDetectShots().shots(m["shots"], Fraction(3, 2), Fraction(3), 0.5, lambda f: None, Never())] == [2.0]


def test_projects_keep_their_history_and_save_only_what_changed(tmp_path, m, probe, empty, ids):
    store = SqliteProjects(str(tmp_path / "p.db"))
    facts = codec.encode(probe.probe(m["ramp"]))
    d = Document(empty)
    for at in (0, 30, 60):
        d = d.apply([codec.edit_from_data({"edit": "insert", "track": "v1", "media": "ramp", "facts": facts, "length": 30, "at": at})], ids)
        store.save(d)
    d = d.undo()
    store.save(d)
    again = SqliteProjects(str(tmp_path / "p.db")).load(empty.id)
    assert again == d and again.can_redo == "Insert" and len(again.past) == 2
    rows = store.db.execute("SELECT side, count(*) FROM steps GROUP BY side ORDER BY side").fetchall()
    assert rows == [("future", 1), ("past", 2)]
    assert store.space_of(empty.id) == "" and [x.project.id for x in store.all("")] == [empty.id] and store.all("alice") == []
    store.delete(empty.id)
    assert store.load(empty.id) is None and store.all("") == [] and store.space_of(empty.id) is None


def test_the_cache_drops_the_oldest_past_its_size(tmp_path):
    c = DiskCache(str(tmp_path / "cache"), limit_bytes=250)
    for i in range(4):
        f = c.scratch(".bin")
        with open(f, "wb") as out:
            out.write(b"x" * 100)
        c.put(f"k{i}", f)
    assert c.get("k0") is None and c.get("k3") and c.get("k2")


def test_media_folders_refuse_paths_outside_them_and_never_overwrite(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "a.mp4").write_bytes(b"x")
    (tmp_path / "secret").write_bytes(b"x")
    f = FolderMedia({"lib": str(tmp_path / "in")}, "lib", "edits")
    assert f.locate("lib:a.mp4").endswith("a.mp4")
    for bad in ("lib:../secret", "other:a.mp4", "lib:", "lib:missing.mp4"):
        with pytest.raises(KeyError):
            f.locate(bad)
    ids = []
    for _ in range(2):
        s = f.scratch(".mp4")
        open(s, "wb").close()
        ids.append(f.deliver(s, "My edit.mp4"))
    assert ids == ["lib:edits/My edit.mp4", "lib:edits/My edit 2.mp4"]
    s = f.scratch(".mp4")
    open(s, "wb").close()
    assert f.deliver(s, "../../x.mp4", ".staging/alice") == "lib:edits/.staging/alice/x.mp4"  # a name is only a name
    with pytest.raises(ValueError):
        f.deliver(f.scratch(".mp4"), "x.mp4", "../elsewhere")


def test_a_still_picture_lasts_as_long_as_it_is_placed(tmp_path, m, probe):
    out = render(tmp_path, m, project(m, probe, [{"edit": "insert", "track": "v1", "media": "picture", "length": 12}]))
    b = brightness(out)
    assert len(b) == 12 and all(abs(x - b[0]) < 1 for x in b) and b[0] > 5  # blue: dark but not black
