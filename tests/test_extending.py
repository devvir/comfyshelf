"""Extend a video with any workflow that makes a video from a picture (app/extending.py)."""
import copy
import json
import random
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import canvas, extending, graph as graph_mod
from app.routes import applying
from tests.test_templates import DEFS

av = pytest.importorskip("av")
np = pytest.importorskip("numpy")
H3 = "local:shelf/Video/h3_image_to_video.json"


def video(at: Path, fps: int, size=(832, 480), frames=8) -> Path:
    with av.open(str(at), "w") as c:
        s = c.add_stream("libx264", rate=fps)
        s.width, s.height, s.pix_fmt = *size, "yuv420p"
        for _ in range(frames):
            c.mux(s.encode(av.VideoFrame.from_ndarray(np.zeros((size[1], size[0], 3), np.uint8), format="rgb24")))
        c.mux(s.encode(None))
    return at


def job_of(wf: dict) -> dict:
    return graph_mod.used(canvas.to_api(wf, DEFS, random.Random(0)), DEFS, None)


def one(job: dict, kind: str) -> dict:
    found = [n for n in job.values() if n["class_type"] == kind]
    assert len(found) == 1, (kind, len(found))
    return found[0]


OFFERED = extending.offered(None)


def test_every_family_that_makes_a_video_from_a_picture_extends_one():
    from app import converting
    assert {t["family"] for t in OFFERED} == set(converting.families_of("i2v"))
    names = {Path(t["path"]).stem for t in OFFERED}
    assert {"h3_image_to_video", "ltx25_image_to_video", "hunyuan15_image_to_video", "kandinsky5_image_to_video", "wan22_camera_move"} <= names
    assert "wan22_image_to_video" not in names      # Extend itself is this one
    assert "wan21_vace_reference" not in names      # its picture is not the first frame


@pytest.mark.parametrize("path", [t["path"] for t in OFFERED], ids=lambda p: Path(p).stem)
def test_each_starts_from_the_videos_last_frame_and_goes_after_it(path, tmp_path):
    """The job each makes: a sound one, that loads the video, starts from its last frame, and saves the two joined."""
    at = video(tmp_path / "v.mp4", 24)
    wf = extending.for_video(extending.template(extending.PREFIX + path, DEFS), at)
    job = job_of(wf)
    assert [p for p in graph_mod.check(job, DEFS) if "isn't in ComfyUI" not in p and "example" not in p] == []  # (but the model files this engine lacks)
    assert not any(n["class_type"] == "LoadImage" for n in job.values())
    join, load = one(job, "ShelfExtendVideo"), one(job, "LoadVideo")
    assert job[join["inputs"]["video"][0]] is load and job[one(job, "SaveVideo")["inputs"]["video"][0]] is join
    last = job[join["inputs"]["last_frame"][0]]
    assert last["class_type"] == "ImageFromBatch" and last["inputs"]["batch_index"] == -1
    # the picture the model starts from is that frame: what reads it, read back from the join, leads there
    seen, todo = set(), [join["inputs"]["part"][0]]
    while todo:
        k = todo.pop()
        if k not in seen:
            seen.add(k)
            todo += [v[0] for v in job[k]["inputs"].values() if isinstance(v, list) and len(v) == 2 and v[0] in job]
    assert next(k for k, n in job.items() if n is last) in seen
    scales = [n["inputs"]["megapixels"] for n in job.values() if n["class_type"] == "ImageScaleToTotalPixels" and not isinstance(n["inputs"]["megapixels"], list)]
    own = extending._setting(extending.template(extending.PREFIX + path, DEFS), "megapixels")
    own = own[0][own[1]] if own else 1
    assert scales and scales[0] == pytest.approx(min(own, 832 * 480 / 1024 / 1024), abs=1e-3)  # the size its model is made for, and never larger than the video
    meta = wf["extra"]["shelf"]
    assert meta["keeps_source"] and meta["applies_to"] == "videos" and "usual" not in meta


def test_a_video_made_with_sound_is_extended_with_sound():
    job = job_of(extending.template(extending.PREFIX + H3, DEFS))
    made = job[one(job, "ShelfExtendVideo")["inputs"]["part"][0]]
    assert made["class_type"] == "CreateVideo" and "audio" in made["inputs"]


def test_a_part_at_another_rate_gets_frames_in_between_and_one_at_the_same_does_not(tmp_path):
    base = extending.template(extending.PREFIX + H3, DEFS)  # 24 frames a second
    same = job_of(extending.for_video(base, video(tmp_path / "a.mp4", 24)))
    assert not any(n["class_type"] == "FrameInterpolate" for n in same.values())
    job = job_of(extending.for_video(base, video(tmp_path / "b.mp4", 16)))
    # the join draws them itself, a stretch of the part at a time: the whole part at several times its frames is never made
    join = one(job, "ShelfExtendVideo")
    assert not any(n["class_type"] == "FrameInterpolate" for n in job.values())
    assert join["inputs"]["smooth_times"] == 2 and job[join["inputs"]["smooth_model"][0]]["class_type"] == "FrameInterpolationModelLoader"
    assert job[join["inputs"]["part"][0]]["class_type"] == "CreateVideo" and one(same, "ShelfExtendVideo")["inputs"].get("smooth_times", 1) == 1
    assert [m["name"] for m in applying._missing(extending.for_video(base, tmp_path / "b.mp4"), DEFS)].count(extending.SMOOTH) == 1  # offered for download
    # a model that takes a frame rate is given the video's
    ltx = extending.for_video(extending.template("extend:local:shelf/Video/ltx25_image_to_video.json", DEFS), video(tmp_path / "c.mp4", 30))
    assert extending.rate_of(ltx) == 30 and not any(n["type"] == "FrameInterpolate" for n in ltx["nodes"])


def test_how_many_frames_in_between():
    assert [extending.times(*x) for x in ((24, 24), (24, 23.976), (24, 16), (16, 24), (48, 24), (16, 32), (25, 16))] == [1, 1, 2, 3, 1, 2, 4]


def test_the_window_has_the_workflows_own_settings_and_a_change_reaches_the_job(monkeypatch, tmp_path):
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=DEFS))
    wf, kind = applying._template(extending.PREFIX + H3)
    shown = {s["name"]: s for s in applying._settings(wf, DEFS)}
    assert kind == "videos" and {"Prompt", "MiniMax H3 model", "Seconds", "megapixels", "seed", "colour strength"} <= set(shown)
    applying._set(wf, {"Prompt": "she laughs", "Seconds": 3, "colour strength": 0.5}, DEFS)
    job = job_of(wf)
    assert one(job, "ShelfExtendVideo")["inputs"]["colour_strength"] == 0.5 and "she laughs" in json.dumps(job)


def test_a_saved_workflow_extends_too_with_or_without_a_box(monkeypatch):
    from tools import templates as builder
    mine = json.loads(Path("templates/Video/wan22_image_to_video.json").read_text())
    flat = _unpacked(builder)
    monkeypatch.setattr("app.saved.read", lambda path: copy.deepcopy(flat if "flat" in path else mine if "boxed" in path else {"1": {"class_type": "LoadImage", "inputs": {}}}))
    for name in ("saved:boxed.json", "saved:me/flat.json"):
        wf = extending.template(extending.PREFIX + name, DEFS)
        assert one(job_of(wf), "ShelfExtendVideo") and any(s["name"] == "Prompt" for s in applying._settings(wf, DEFS))
        assert wf["extra"]["shelf"]["menu"] == f"Extend: {name.removeprefix('saved:').removesuffix('.json')}"
    with pytest.raises(extending.NotThis, match="saved without its canvas"):
        extending.template("extend:saved:api.json", DEFS)


def _unpacked(builder) -> dict:
    """The template as it is before it is packed in a box: a workflow someone laid out node by node."""
    kept = builder.subgraphs.pack
    builder.subgraphs.pack = lambda wf, *a, **k: wf
    try:
        return builder.build("video/wan22_image_to_video", DEFS)[1]
    finally:
        builder.subgraphs.pack = kept


def test_a_workflow_that_does_not_start_from_one_picture_says_so():
    two = json.loads(Path("templates/Video/h3_first_last_frame.json").read_text())
    assert not extending.fits(two)
    with pytest.raises(extending.NotThis):
        extending.of(two)


def test_the_templates_made_to_extend_are_offered_under_their_family_like_the_rest(monkeypatch, tmp_path):
    from app import db
    from app.routes import applying
    db.release()
    db.init(tmp_path / "t.sqlite")
    ways = [t for t in applying.applicable() if t["keeps_source"]]
    assert ways and all(t.get("family") and t.get("family_label") and t.get("label") for t in ways)
    wan = [t["label"] for t in ways if t["family"] == "wan"]
    assert wan[:2] == ["Extend", "Extend, same person"] and len(wan) > 2
    db.release()
