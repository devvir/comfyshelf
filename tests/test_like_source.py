"""A job with no prompt of its own (a template that recolours or smooths a video) makes a file described as its
source: its prompt, model and settings (made.like_extra), while its job and signature stay its own."""
from __future__ import annotations

from app import arrival, made, workflow

from . import samples


def test_a_video_made_without_a_prompt_is_described_as_its_source(tmp_path):
    source = samples.graph(ckpt="juggernautXL_ragnarok.safetensors", loras=())
    job = {"1": {"class_type": "LoadVideo", "inputs": {"file": "shelf-0123456789abcdef.mp4"}},
           "2": {"class_type": "GetVideoComponents", "inputs": {"video": ["1", 0]}},
           "3": {"class_type": "CreateVideo", "inputs": {"images": ["2", 0], "fps": ["2", 2]}},
           "4": {"class_type": "SaveVideo", "inputs": {"video": ["3", 0], "filename_prefix": "video/ComfyUI", "format": "auto", "codec": "auto"}}}
    extra = made.like_extra(source)["extra_pnginfo"]
    path = samples.write_mp4(tmp_path / "fixed.mp4", job, extra=extra)
    meta, graph_json, _w, _h, err, sig = arrival.parse_file(path)
    assert err is None and meta and "juggernaut" in (meta.get("model") or "").lower(), meta
    assert meta.get("positive"), meta
    assert sig == workflow.signature(job) != workflow.signature(source)  # its own job, never taken for its source
    # without the description: its own job, which says nothing of what it shows
    plain = samples.write_mp4(tmp_path / "plain.mp4", job)
    assert not (arrival.parse_file(plain)[0] or {}).get("positive")


def test_its_card_says_the_same_while_the_job_waits_and_runs():
    """The gallery's card of a waiting or running job is read from the job: one with no prompt of its own showed "no
    metadata" and its job's id until the file arrived."""
    import json

    from app import placeholders
    source = samples.graph(ckpt="juggernautXL_ragnarok.safetensors", loras=())
    job = {"1": {"class_type": "LoadVideo", "inputs": {"file": "shelf-0123456789abcdef.mp4"}},
           "4": {"class_type": "SaveVideo", "inputs": {"video": ["1", 0], "filename_prefix": "video/ComfyUI", "format": "auto", "codec": "auto"}}}

    class Row(dict):
        pass
    row = Row(id="p1", graph=json.dumps(job), extra=json.dumps(made.like_extra(source)), created_at=1.0, profile=0)
    vals, meta = placeholders.values(row)
    assert vals["has_meta"] and "juggernaut" in (vals["model"] or "").lower() and vals["positive"] and vals["kind"] == "videos"
    assert vals["gen_sig"] == workflow.signature(job)  # its own job's: not taken for its source's
    plain, _ = placeholders.values(Row(id="p2", graph=json.dumps(job), extra=None, created_at=1.0, profile=0))
    assert not plain["has_meta"]
