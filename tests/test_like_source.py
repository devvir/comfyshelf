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
