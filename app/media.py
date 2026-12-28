"""The files the library holds: PNG images and videos. What a file carries (ComfyUI's prompt and workflow, and
ComfyShelf's own values) is read the same way from both: a PNG's text chunks, a video's metadata tags (ComfyUI's
SaveVideo writes each as a JSON string, as SaveImage does in a PNG). A video's picture, for its thumbnail, is a
frame a third of the way in: an image-to-video's first frame is the picture it started from, which says nothing of
the motion."""
from __future__ import annotations

import contextlib
from collections.abc import Iterator
from pathlib import Path

from PIL import Image

from . import kinds, quickstart

IMAGE_EXT = (".png",)
VIDEO_EXT = (".mp4", ".webm", ".mov", ".mkv")
MEDIA_EXT = IMAGE_EXT + VIDEO_EXT
FRAME_AT = 1 / 3  # the thumbnail's frame: this far into the video (its start is the picture an image-to-video began from)


KINDS = {"images": "Images", "videos": "Videos"}  # images.kind: what the gallery shows one at a time
MODEL_EXT = (".safetensors", ".sft", ".ckpt", ".pt", ".pth", ".gguf", ".bin", ".onnx")  # a model file, of any kind
# the nodes that load and save each kind of file: what a workflow makes from what (converting.kind_of) and what a
# job's card is (kind_of_graph) are read from these
IMAGE_IN = frozenset({"LoadImage"})
VIDEO_IN = frozenset({"LoadVideo", "VHS_LoadVideo", "VHS_LoadVideoPath"})
IMAGE_OUT = frozenset({"SaveImage"})
VIDEO_OUT = frozenset({"SaveVideo", "SaveWEBM", "SaveAnimatedWEBP", "SaveAnimatedPNG", "VHS_VideoCombine"})


def is_model_file(name: object) -> bool:
    return isinstance(name, str) and name.lower().endswith(MODEL_EXT)


def node_types(wf: dict | None) -> list[str]:
    """Every node's type, of a workflow file (with its subgraphs) or a job (API format)."""
    if not isinstance(wf, dict):
        return []
    if isinstance(wf.get("nodes"), list):
        subs = ((wf.get("definitions") or {}).get("subgraphs") or [])
        return [n.get("type", "") for n in wf["nodes"]] + [n.get("type", "") for s in subs for n in s.get("nodes") or []]
    return [n.get("class_type", "") for n in wf.values() if isinstance(n, dict)]


def is_video(path: str | Path) -> bool:
    return Path(path).suffix.lower() in VIDEO_EXT


def kind(path: str | Path) -> str:
    """A file's kind (images.kind), by its name (kinds.py: a picture, a video, or one an extension added)."""
    return kinds.id_of(path)


def kind_of_graph(graph: dict | None) -> str:
    """What a workflow or a job makes (a job's card while it waits or runs): "videos" or "images", by the node that
    saves its result."""
    return kinds.made_by(node_types(graph))


@contextlib.contextmanager
def opened(file) -> Iterator[Image.Image]:
    """A picture file (or its bytes, as a file) to read. One that is damaged is an OSError wherever in it that shows, as for any
    unreadable file: Pillow says some of it as a SyntaxError."""
    try:
        with Image.open(file) as im:
            yield im
    except (SyntaxError, EOFError, Image.DecompressionBombError) as e:
        raise OSError(f"{getattr(file, 'name', file)} cannot be read as a picture: {e}") from None


def info(path: str | Path) -> tuple[dict[str, str], int, int]:
    """(what the file carries, by name: prompt, workflow, comfyshelf...; its width; its height), read as its kind reads it."""
    k = kinds.of(path)
    return (k.info if k and k.info else _picture_info)(Path(path))


def _picture_info(path: Path) -> tuple[dict[str, str], int, int]:
    with opened(path) as im:
        return {k: v for k, v in im.info.items() if isinstance(v, str)}, *im.size


def _video_info(path: Path) -> tuple[dict[str, str], int, int]:
    import av
    try:  # a video still being written (no index yet, no codec) cannot be read: said as such, like any unreadable file
        with av.open(str(path)) as c:
            tags = {k.lower(): v for k, v in c.metadata.items()}
            v = c.streams.video[0] if c.streams.video else None
            w, h = (v.codec_context.width, v.codec_context.height) if v and v.codec_context else (0, 0)
    except (av.error.FFmpegError, AttributeError, IndexError) as e:
        raise OSError(f"{Path(path).name} cannot be read as a video: {e}") from None
    if "prompt" not in tags and tags.get("comment", "").lstrip().startswith("{"):  # one tag holding them all
        import json
        try:
            tags.update({k: v if isinstance(v, str) else json.dumps(v) for k, v in json.loads(tags["comment"]).items()})
        except ValueError:
            pass
    return tags, w, h


def duration(path: str | Path) -> float | None:
    """A video's length in seconds: None for a picture, -1 for a video that cannot be read (so it is not read again)."""
    if not is_video(path):
        return None
    rate, n = timing(path)
    return round(n / rate, 3) if rate and n else -1.0


@contextlib.contextmanager
def picture(path: str | Path, at: float = FRAME_AT) -> Iterator[Image.Image]:
    """The file as a picture, as its kind makes one: an image itself; a video's frame this far into it (0: the start,
    1: the end); for a kind an extension added, what that kind draws."""
    k = kinds.of(path)
    if k is not None and k.picture is not None:
        with k.picture(Path(path), at) as im:
            yield im
        return
    with opened(path) as im:
        yield im


@contextlib.contextmanager
def _video_picture(path: Path, at: float) -> Iterator[Image.Image]:
    yield _frame(path, at)


@contextlib.contextmanager
def _own_picture(path: Path, at: float) -> Iterator[Image.Image]:
    with opened(path) as im:
        yield im


def _frame(path: str | Path, at: float) -> Image.Image:
    import av
    with av.open(str(path)) as c:
        s = c.streams.video[0]
        target = s.duration * at if s.duration else None  # in the stream's time base
        if target:
            c.seek(int(target), stream=s, any_frame=False, backward=True)  # the key frame before it, then decoded up to it
        last = None
        for f in c.decode(s):
            last = f
            if target is None or f.pts is None or f.pts >= target:
                break
        if last is not None:
            return last.to_image()
    raise OSError(f"{path} has no frame")


def fps(path: str | Path) -> float | None:
    """A video's frame rate (frames a second). None: not a video, or not readable."""
    return timing(path)[0]


def timing(path: str | Path) -> tuple[float | None, int | None]:
    """A video's frame rate and how many frames it has (counted from its length when the file does not say).
    None: not a video, or not readable."""
    if not is_video(path):
        return None, None
    import av
    try:
        with av.open(str(path)) as c:
            s = c.streams.video[0]
            r = s.average_rate or s.guessed_rate
            rate = float(r) if r else None
            n = s.frames or None
            if not n and rate:
                secs = float(s.duration * s.time_base) if s.duration else (c.duration / 1_000_000 if c.duration else None)
                n = round(secs * rate) if secs else None
            return rate, n
    except (OSError, IndexError, av.error.FFmpegError):
        return None, None


TRIM_CRF = 18  # the engine's own (ComfyUI's Save Video), with its preset: the same H.264 headers, so Extend copies a
# trimmed video's frames instead of encoding them again (ComfyUI's Concatenate Video joins videos whose headers match)


def _colour_tags(cc) -> dict:
    """A video's colour tags (how its YUV is turned back into RGB): its own where it has them, else BT.709 in TV range,
    as ComfyUI writes them. Left out, a player or the engine guesses, and the colours shift."""
    from av.video.reformatter import ColorPrimaries, ColorRange, ColorTrc, Colorspace
    UNSET = 2  # "unspecified" in FFmpeg's numbering
    return {"color_primaries": cc.color_primaries if int(cc.color_primaries) != UNSET else ColorPrimaries.BT709,
            "color_trc": cc.color_trc if int(cc.color_trc) != UNSET else ColorTrc.BT709,
            "colorspace": cc.colorspace if int(cc.colorspace) != UNSET else Colorspace.ITU709,
            "color_range": cc.color_range if int(cc.color_range) else ColorRange.MPEG}


def trim(src: str | Path, dest: str | Path, start: float, end: float) -> int:
    """The part of a video from start to end (seconds, both frames kept), written to dest: the same frame rate and
    size, its metadata as it was (the prompt and workflow it was made with), its sound cut the same way. How many
    frames. Encoded again, so the cut falls on any frame, not only on a key frame."""
    import av
    with av.open(str(src)) as i:
        vin = i.streams.video[0]
        rate = vin.average_rate or vin.guessed_rate or 16
        first, last = int(start * float(rate)), int(end * float(rate))  # the frames kept, by number (start, end: inside them)
        ain = i.streams.audio[0] if i.streams.audio else None
        out = av.open(str(dest), mode="w", options={"movflags": quickstart.FLAGS})
        try:
            for k, v in i.metadata.items():
                out.metadata[k] = v
            vout = out.add_stream("libx264", rate=rate)
            vout.codec_context.width, vout.codec_context.height = vin.codec_context.width, vin.codec_context.height
            vout.codec_context.pix_fmt = "yuv420p"
            vout.codec_context.options = {"crf": str(TRIM_CRF)}
            tags = _colour_tags(vin.codec_context)
            for k, v in tags.items():  # how its colours are to be read, as the original says (else as the engine writes them)
                setattr(vout.codec_context, k, v)
            from fractions import Fraction
            tb = 1 / Fraction(rate)  # a frame's place: its number
            vout.codec_context.time_base = tb
            aout = out.add_stream("aac", rate=ain.codec_context.sample_rate) if ain else None
            n = 0
            for f in i.decode(*(s for s in (vin, ain) if s)):
                t = float(f.time) if f.time is not None else None
                if t is None:
                    continue
                if isinstance(f, av.VideoFrame):
                    if not first <= round(t * float(rate)) <= last:  # a frame's number, from its time
                        continue
                elif t < first / float(rate) or t >= (last + 1) / float(rate):  # sound: the kept frames' time
                    continue
                if isinstance(f, av.VideoFrame):
                    frame = f.reformat(format="yuv420p")
                    for k, v in tags.items():
                        setattr(frame, k, v)
                    frame.pts, frame.time_base = n, tb  # counted again from the cut, in frames
                    for p in vout.encode(frame):
                        out.mux(p)
                    n += 1
                elif aout is not None:
                    f.pts = None
                    for p in aout.encode(f):
                        out.mux(p)
            for st in (vout, aout):
                if st is not None:
                    for p in st.encode():
                        out.mux(p)
        finally:
            out.close()
    if not n:
        Path(dest).unlink(missing_ok=True)
        raise ValueError("No frame falls between the start and the end.")
    return n


def merge(parts: list[tuple[str | Path, float | None, float | None]], dest: str | Path, fit: str = "crop", told: dict[str, str] | None = None) -> int:
    """Videos one after another as one video, written to dest. parts: each video with the part of it to use (start,
    end in seconds, both frames kept; None: from its start, to its end). The first video says what the result is:
    its size, its frame rate, how its colours are read, and its metadata (the prompt and workflow it was made with).
    A video of another size is scaled to that size: fit "crop" fills it and cuts what sticks out, "bars" shows it whole
    with black bars. A video of another frame rate keeps its speed (frames repeated or left out). The sound follows,
    with silence for a video that has none, when any of them has sound. told: metadata in place of the first video's.
    How many frames."""
    import av
    from fractions import Fraction
    if len(parts) < 2:
        raise ValueError("Merging takes at least two videos.")
    with av.open(str(parts[0][0])) as first:
        v0 = first.streams.video[0]
        rate = v0.average_rate or v0.guessed_rate or Fraction(16)
        W, H = v0.codec_context.width, v0.codec_context.height
        tags, metadata = _colour_tags(v0.codec_context), {**dict(first.metadata), **(told or {})}
    sound = []
    for path, _, _ in parts:
        with av.open(str(path)) as i:
            sound.append(bool(i.streams.audio))
    out = av.open(str(dest), mode="w", options={"movflags": quickstart.FLAGS})
    n = 0
    try:
        for k, v in metadata.items():
            out.metadata[k] = v
        vout = out.add_stream("libx264", rate=rate)
        vout.codec_context.width, vout.codec_context.height, vout.codec_context.pix_fmt = W, H, "yuv420p"
        vout.codec_context.options = {"crf": str(TRIM_CRF)}
        for k, v in tags.items():
            setattr(vout.codec_context, k, v)
        tb = 1 / Fraction(rate)
        vout.codec_context.time_base = tb
        aout = out.add_stream("aac", rate=MERGE_RATE, layout="stereo") if any(sound) else None
        resample = av.AudioResampler(format="fltp", layout="stereo", rate=MERGE_RATE) if aout else None

        def write(frame) -> None:
            nonlocal n
            for k, v in tags.items():
                setattr(frame, k, v)
            frame.pts, frame.time_base = n, tb
            for p in vout.encode(frame):
                out.mux(p)
            n += 1

        def hear(frames) -> None:
            for f in frames:
                f.pts = None
                for p in aout.encode(f):
                    out.mux(p)

        for (path, start, end), has_sound in zip(parts, sound):
            base, shown, heard = n, None, 0.0  # where this part starts in the result; its last frame written; seconds of its sound written
            with av.open(str(path)) as i:
                vin = i.streams.video[0]
                r = float(vin.average_rate or vin.guessed_rate or rate)
                a, b = int((start or 0) * r), (int(end * r) if end is not None else None)  # the frames kept, by number
                ain = i.streams.audio[0] if has_sound and aout else None
                for f in i.decode(*(s for s in (vin, ain) if s)):
                    if f.time is None:
                        continue
                    t = float(f.time)
                    if isinstance(f, av.VideoFrame):
                        k = round(t * r)
                        if k < a or (b is not None and k > b):
                            continue
                        shown = _fitted(f, W, H, fit)
                        at = base + round((k - a) / r * float(rate))  # its place in the result, at the result's rate
                        while n <= at:  # (a slower video: its frame again until the next one's time; a faster one: some are passed)
                            write(shown.reformat(format="yuv420p") if n < at else shown)
                    elif t >= a / r and (b is None or t < (b + 1) / r):
                        for g in resample.resample(f):
                            heard += g.samples / MERGE_RATE
                            hear([g])
            if shown is None:
                raise ValueError(f"No frame of {Path(path).name} falls between its start and its end.")
            if aout:  # this part's sound as long as its picture: silence for what is missing (a video without sound: all of it)
                missing = round(((n - base) / float(rate) - heard) * MERGE_RATE)
                while missing > 0:
                    quiet = av.AudioFrame(format="fltp", layout="stereo", samples=min(missing, 1024))
                    for plane in quiet.planes:
                        plane.update(bytes(plane.buffer_size))
                    quiet.sample_rate = MERGE_RATE
                    hear([quiet])
                    missing -= quiet.samples
        if aout:
            hear(resample.resample(None))
        for st in (vout, aout):
            if st is not None:
                for p in st.encode():
                    out.mux(p)
    except BaseException:
        out.close()
        Path(dest).unlink(missing_ok=True)
        raise
    out.close()
    return n


MERGE_RATE = 48000  # the merged video's sound: each video's, brought to this rate in stereo


def _fitted(frame, w: int, h: int, fit: str):
    """A video frame at another size (yuv420p): unchanged when it has that size; else scaled to fill it with what
    sticks out cut away (crop), or shown whole with black bars (bars)."""
    if (frame.width, frame.height) == (w, h):
        return frame.reformat(format="yuv420p")
    im = frame.to_image()
    scale = (max if fit == "crop" else min)(w / im.width, h / im.height)
    size = (max(2, round(im.width * scale)), max(2, round(im.height * scale)))
    im = im.resize(size, Image.LANCZOS)
    canvas = Image.new("RGB", (w, h))
    canvas.paste(im, ((w - size[0]) // 2, (h - size[1]) // 2))
    import av
    return av.VideoFrame.from_image(canvas).reformat(format="yuv420p")


# the core's own kinds, in the list as an extension's are (kinds.py)
kinds.add(kinds.Kind("images", "Images", "image", IMAGE_EXT, IMAGE_OUT, _picture_info, _own_picture, letter="i", ins=IMAGE_IN, load="LoadImage", load_input="image"))
kinds.add(kinds.Kind("videos", "Videos", "video", VIDEO_EXT, VIDEO_OUT, _video_info, _video_picture, slow=True, letter="v", ins=VIDEO_IN, load="LoadVideo"))
