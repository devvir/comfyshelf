"""The files the library holds: PNG images and videos. What a file carries (ComfyUI's prompt and workflow, and
ComfyShelf's own values) is read the same way from both: a PNG's text chunks, a video's metadata tags (ComfyUI's
SaveVideo writes each as a JSON string, as SaveImage does in a PNG). A video's picture, for its thumbnail, is a
frame a third of the way in: an image-to-video's first frame is the picture it started from, which says nothing of
the motion."""
from __future__ import annotations

from pathlib import Path

from PIL import Image

IMAGE_EXT = (".png",)
VIDEO_EXT = (".mp4", ".webm", ".mov", ".mkv")
MEDIA_EXT = IMAGE_EXT + VIDEO_EXT
FRAME_AT = 1 / 3  # the thumbnail's frame: this far into the video (its start is the picture an image-to-video began from)


KINDS = {"images": "Images", "videos": "Videos"}  # images.kind: what the gallery shows one at a time
VIDEO_NODES = ("SaveVideo", "SaveWEBM", "VHS_VideoCombine")  # what saves a job's result as a video


def is_video(path: str | Path) -> bool:
    return Path(path).suffix.lower() in VIDEO_EXT


def kind(path: str | Path) -> str:
    """A file's kind (images.kind), by its name."""
    return "videos" if is_video(path) else "images"


def kind_of_graph(graph: dict | None) -> str:
    """What a job will make (its card while it waits or runs), by the node that saves its result."""
    nodes = graph.values() if isinstance(graph, dict) else ()
    return "videos" if any(isinstance(n, dict) and n.get("class_type") in VIDEO_NODES for n in nodes) else "images"


def info(path: str | Path) -> tuple[dict[str, str], int, int]:
    """(what the file carries, by name: prompt, workflow, comfyshelf...; its width; its height)."""
    if not is_video(path):
        with Image.open(path) as im:
            return {k: v for k, v in im.info.items() if isinstance(v, str)}, *im.size
    import av
    with av.open(str(path)) as c:
        tags = {k.lower(): v for k, v in c.metadata.items()}
        v = c.streams.video[0] if c.streams.video else None
        w, h = (v.codec_context.width, v.codec_context.height) if v else (0, 0)
    if "prompt" not in tags and tags.get("comment", "").lstrip().startswith("{"):  # one tag holding them all
        import json
        try:
            tags.update({k: v if isinstance(v, str) else json.dumps(v) for k, v in json.loads(tags["comment"]).items()})
        except ValueError:
            pass
    return tags, w, h


def picture(path: str | Path, at: float = FRAME_AT) -> Image.Image:
    """The file as a picture: an image itself; a video's frame this far into it (0: the start, 1: the end)."""
    if not is_video(path):
        return Image.open(path)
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
