"""TEMPORARY: remove with engine/comfyshelf_repair. A video trimmed before 2026-12-20 (no colour tags) read by the engine
with BT.601: the repair's conversion takes the colours back to those the video was made with."""
import importlib.util
import io
from pathlib import Path

import numpy as np


def test_the_cast_of_an_untagged_trim_is_undone():
    import av
    from av.video.reformatter import ColorPrimaries, ColorRange, ColorTrc, Colorspace
    spec = importlib.util.spec_from_file_location("repair", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_repair" / "__init__.py")
    repair = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(repair)
    picture = np.zeros((96, 128, 3), np.uint8)
    picture[:, :64], picture[:, 64:] = (200, 60, 50), (70, 150, 210)  # a warm and a cool colour

    def video(frames, tagged):
        buf = io.BytesIO()
        with av.open(buf, "w", format="mp4") as out:
            s = out.add_stream("libx264", rate=16)
            cc = s.codec_context
            cc.width, cc.height, cc.pix_fmt, cc.options = 128, 96, "yuv420p", {"crf": "10"}
            if tagged:  # as the engine writes
                cc.color_primaries, cc.color_trc, cc.colorspace, cc.color_range = ColorPrimaries.BT709, ColorTrc.BT709, Colorspace.ITU709, ColorRange.MPEG
            for f in frames:
                for p in s.encode(f):
                    out.mux(p)
            for p in s.encode():
                out.mux(p)
        buf.seek(0)
        return buf

    def read(buf):  # as the engine's Load Video
        buf.seek(0)
        with av.open(buf) as c:
            return [f.to_ndarray(format="gbrpf32le") for f in c.decode(video=0)][0]

    made = video([av.VideoFrame.from_ndarray(picture, format="rgb24").reformat(format="yuv420p", dst_colorspace=Colorspace.ITU709)] * 2, True)
    made.seek(0)
    with av.open(made) as c:
        trimmed = video([f.reformat(format="yuv420p") for f in c.decode(video=0)], False)  # the old Trim: same YUV, no tags
    right, cast = read(made), read(trimmed)
    assert np.abs(cast - right).max() * 255 > 5  # the cast
    fixed = np.clip(cast @ np.array(repair.FIX).T, 0, 1)
    assert np.abs(fixed - right).max() * 255 < 3
