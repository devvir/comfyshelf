"""A video that starts as soon as it is opened. An MP4 says where its frames are in a table (the moov box), and what
writes one puts the table at the end: a browser must fetch the start of the file, then its end, then the start again
before it can show a frame, and over a slow connection that is seconds of nothing. With the table first, the first
bytes that arrive are enough to play.

make() moves the table to the front of a video as it arrives from an engine, without encoding anything again: the
same frames, sound and metadata (the prompt and the workflow it was made with). What ComfyShelf writes itself (a cut,
videos joined) is written that way from the start (media.py: FLAGS)."""
from __future__ import annotations

import os
import struct
from pathlib import Path

OWN = ("major_brand", "minor_version", "compatible_brands")  # what the file says of its own format: written anew, not copied
FLAGS = "use_metadata_tags+faststart"  # for what writes an MP4: its metadata kept as named, its table first


def ready(path: str | Path) -> bool:
    """Whether a video starts at once: its table comes before its frames. True for what is not an MP4 (nothing to do)."""
    try:
        with open(path, "rb") as f:
            size = os.fstat(f.fileno()).st_size
            at = 0
            while at + 8 <= size:
                f.seek(at)
                n, kind = struct.unpack(">I4s", f.read(8))
                if at == 0 and kind != b"ftyp":
                    return True  # not an MP4
                if kind == b"moov":
                    return True
                if kind == b"mdat":
                    return False
                if n == 1:
                    n = struct.unpack(">Q", f.read(8))[0]
                if n < 8:
                    return True  # (a box that runs to the end of the file, or one not understood: left alone)
                at += n
    except (OSError, struct.error):
        pass
    return True


def make(path: str | Path) -> bool:
    """The video's table moved to its front, in place. True when the file was written again. Anything that does not
    come out the same (its frames, its sound, its metadata) leaves the file as it was."""
    path = Path(path)
    if ready(path):
        return False
    import av
    tmp = path.with_name(f".{path.name}.quick")
    try:
        with av.open(str(path)) as i, av.open(str(tmp), "w", format="mp4", options={"movflags": FLAGS}) as o:
            told = {k: v for k, v in i.metadata.items() if k not in OWN}
            o.metadata.update(told)
            to = {s.index: o.add_stream_from_template(s) for s in i.streams if s.type in ("video", "audio")}
            if not to:
                raise ValueError("no video in it")
            n = 0
            for p in i.demux(*[s for s in i.streams if s.index in to]):
                if p.dts is None:
                    continue
                p.stream = to[p.stream.index]
                o.mux(p)
                n += 1
        with av.open(str(tmp)) as o:
            same = {k: v for k, v in o.metadata.items() if k not in OWN} == told and sum(1 for p in o.demux() if p.dts is not None) == n
        if not same or not ready(tmp):
            raise ValueError("it did not come out the same")
        os.replace(tmp, path)
        return True
    except Exception:  # noqa: BLE001 - a video is never lost to this: as it was, and slower to start
        tmp.unlink(missing_ok=True)
        return False
