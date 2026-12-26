"""A project as MLT XML.

Layout: one playlist per track, under a tractor that mixes every track's sound and draws each video track over the
ones below it, above a black, silent background. A clip is played by its own producer (`timewarp` when it is sped up,
slowed down or reversed). Where two clips are joined by a transition, the overlap is a small tractor of its own holding
the end of the first clip and the start of the second, blended by the transition's kind; the rest of each clip is a
plain playlist entry. Effects become filters on every entry that shows part of the clip, with animated values placed
relative to that part.
"""
import os
import xml.etree.ElementTree as ET
from fractions import Fraction
from typing import Callable

from ...domain.media import colour_of
from ...domain.model import Clip, Project, Track
from .effects import FILTERS
from .parts import Piece, Service
from .transitions import BUILDERS


class Lumas:
    """Luma maps for wipes, written once into a folder (MLT reads them from files)."""

    def __init__(self, folder: str):
        self.folder = folder

    def horizontal(self) -> str:
        path = os.path.join(self.folder, "wipe-horizontal.pgm")
        if not os.path.exists(path):
            os.makedirs(self.folder, exist_ok=True)
            w, h = 256, 4
            body = bytes(x for _ in range(h) for x in range(w))
            tmp = f"{path}.{os.getpid()}"
            with open(tmp, "wb") as f:
                f.write(f"P5\n{w} {h}\n255\n".encode() + body)
            os.replace(tmp, path)
        return path


def _prop(el: ET.Element, name: str, value) -> None:
    ET.SubElement(el, "property", name=name).text = _text(value)


def _text(value) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float):
        return f"{value:.6f}".rstrip("0").rstrip(".") or "0"
    return str(value)


def _service(parent: ET.Element, tag: str, s: Service, **attrs) -> ET.Element:
    el = ET.SubElement(parent, tag, {k: _text(v) for k, v in attrs.items()})
    _prop(el, "mlt_service", s.service)
    for k, v in s.props.items():
        _prop(el, k, v)
    return el


def _producer(root: ET.Element, c: Clip, rate: Fraction, location: str, audio_only: bool) -> int:
    """Adds the clip's producer; returns the producer frame that the clip's first frame shows."""
    el = ET.SubElement(root, "producer", id=f"p_{c.id}")
    if colour := colour_of(c.media):
        _prop(el, "mlt_service", "color")
        _prop(el, "resource", f"0x{colour[1:]:f<8}")
        _prop(el, "length", 2_000_000_000)
        return 0
    if c.facts.duration is None:  # a still picture: any length
        _prop(el, "resource", location)
        _prop(el, "length", 2_000_000_000)
        _prop(el, "ttl", 1)
        return 0
    if c.held:  # one frame, frozen; the producer is made long enough for an entry of any length to start at it
        _prop(el, "mlt_service", "avformat")
        _prop(el, "resource", location)
        base = round(c.source_in * rate)
        _prop(el, "length", base + c.length + 1)
    elif c.speed == 1 and not c.reversed:
        _prop(el, "mlt_service", "avformat")
        _prop(el, "resource", location)
        base = round(c.source_in * rate)
    else:
        speed = -c.speed if c.reversed else c.speed
        _prop(el, "mlt_service", "timewarp")
        _prop(el, "resource", f"{float(speed):.6f}:{location}")
        _prop(el, "warp_pitch", 1)  # keeps voices at their pitch
        first = (c.facts.duration - c.source_out(rate)) if c.reversed else c.source_in
        base = round(first * rate / c.speed)
    if audio_only:
        _prop(el, "video_index", -1)
    return base


def _entry(parent: ET.Element, c: Clip, base: int, piece: Piece) -> None:
    # A held frame's every piece starts at the frame and freezes it there, silent; the rest read their own frames.
    first = base if c.held else base + piece.start
    last = first + piece.frames - 1
    el = ET.SubElement(parent, "entry", producer=f"p_{c.id}", **{"in": str(first), "out": str(last)})
    if c.held:
        _service(el, "filter", Service("freeze", {"frame": 0}), **{"in": first, "out": last})  # counted from the entry
    if c.held or c.silent:
        _service(el, "filter", Service("volume", {"gain": 0}), **{"in": first, "out": last})
    for e in c.effects:
        make = FILTERS.get(e.kind)
        if make is None:
            raise RuntimeError(f"This renderer cannot make the effect {e.kind}.")
        for f in make(dict(e.params), piece):  # in and out as the entry's, so animated values count from its start
            _service(el, "filter", f, **{"in": 0 if f.from_source else first, "out": last})


def _track(root: ET.Element, t: Track, rate: Fraction, locate: Callable[[str], str], lumas: Lumas, size: tuple[int, int],
           scale: float, motion: "Motion | None") -> str:
    def measured(c: Clip):  # the clip's measured motion at this scale, for settings: None until measured
        return lambda settings: motion(c, settings, scale) if motion else None

    bases = {c.id: _producer(root, c, rate, locate(c.media), t.kind == "audio") for c in t.clips}
    clips = {c.id: c for c in t.clips}
    incoming = {x.right: x for x in t.transitions}
    outgoing = {x.left: x for x in t.transitions}
    items = []  # (timeline start, length, write(playlist))
    for c in t.clips:
        lead = incoming[c.id].length if c.id in incoming else 0
        tail = outgoing[c.id].length if c.id in outgoing else 0
        if c.length - lead - tail > 0:
            piece = Piece(lead, c.length - tail, c.length, rate, locate, *size, scale, measured(c))
            items.append((c.start + lead, piece.frames, lambda pl, c=c, piece=piece: _entry(pl, c, bases[c.id], piece)))
    for x in t.transitions:
        a, b = clips[x.left], clips[x.right]
        tid = f"t_{x.id}"
        tractor = ET.SubElement(root, "tractor", id=tid, **{"in": "0", "out": str(x.length - 1)})
        multi = ET.SubElement(tractor, "multitrack")
        for side, c, piece in (("a", a, Piece(a.length - x.length, a.length, a.length, rate, locate, *size, scale, measured(a))),
                               ("b", b, Piece(0, x.length, b.length, rate, locate, *size, scale, measured(b)))):
            pl = ET.SubElement(multi, "playlist", id=f"{tid}_{side}")
            _entry(pl, c, bases[c.id], piece)
        video, filters = BUILDERS[x.kind](x.length, lumas)
        for v in video:
            _service(tractor, "transition", v, a_track=0, b_track=1, **{"in": 0, "out": x.length - 1})
        _service(tractor, "transition", Service("mix", {"start": 0.0, "end": 1.0}), a_track=0, b_track=1, **{"in": 0, "out": x.length - 1})
        for f in filters:
            _service(tractor, "filter", f)
        items.append((b.start, x.length, lambda pl, tid=tid, n=x.length: ET.SubElement(pl, "entry", producer=tid, **{"in": "0", "out": str(n - 1)})))
    pl = ET.Element("playlist", id=f"track_{t.id}")
    at = 0
    for start, length, write in sorted(items, key=lambda i: i[0]):
        if start > at:
            ET.SubElement(pl, "blank", length=str(start - at))
        write(pl)
        at = start + length
    root.append(pl)
    return pl.get("id")


Motion = Callable[[Clip, dict, float], "str | None"]  # (clip, measuring settings, scale) -> its motion file, if measured


def to_xml(project: Project, locate: Callable[[str], str], lumas: Lumas, blend: str = "frei0r.cairoblend",
           size: tuple[int, int] | None = None, motion: Motion | None = None) -> str:
    """The project as an MLT document, `melt` ready. `blend` draws one video track over another. `size` is the size
    to render at when it is smaller than the project's (a preview). The profile is written at that size, since melt
    works every frame at the profile's size: a preview is then made small, not made large and shrunk at the end.
    Filters get the scale to the project's size in their piece."""
    width, height = size if size and size[0] < project.width else (project.width, project.height)
    scale = width / project.width
    rate = project.rate
    total = max(project.duration, 1)
    root = ET.Element("mlt", LC_NUMERIC="C", producer="main")
    ET.SubElement(root, "profile", description=f"{width}x{height}", width=str(width), height=str(height),
                  progressive="1", sample_aspect_num="1", sample_aspect_den="1", display_aspect_num=str(project.width),
                  display_aspect_den=str(project.height), frame_rate_num=str(rate.numerator), frame_rate_den=str(rate.denominator),
                  colorspace="709")
    black = ET.SubElement(root, "producer", id="black", **{"in": "0", "out": str(total - 1)})
    for k, v in (("mlt_service", "color"), ("resource", "#000000"), ("length", total), ("set.test_audio", 0)):
        _prop(black, k, v)
    bg = ET.SubElement(root, "playlist", id="background")
    ET.SubElement(bg, "entry", producer="black", **{"in": "0", "out": str(total - 1)})
    playlists = [_track(root, t, rate, locate, lumas, (project.width, project.height), scale, motion) for t in project.tracks]
    main = ET.SubElement(root, "tractor", id="main", **{"in": "0", "out": str(total - 1)})
    multi = ET.SubElement(main, "multitrack")
    ET.SubElement(multi, "track", producer="background")
    for t, pid in zip(project.tracks, playlists):
        hide = {(False, False): "", (True, False): "video", (False, True): "audio", (True, True): "both"}[
            (t.hidden or t.kind == "audio", t.muted)]
        attrs = {"producer": pid, **({"hide": hide} if hide else {})}
        ET.SubElement(multi, "track", attrs)
    for i, t in enumerate(project.tracks, start=1):
        _service(main, "transition", Service("mix", {"sum": 1, "always_active": 1}), a_track=0, b_track=i)
        if t.kind == "video":
            _service(main, "transition", Service(blend, {"always_active": 1}), a_track=0, b_track=i)
    return ET.tostring(root, encoding="unicode")


def measuring_xml(project: Project, clip: Clip, location: str, out: str, settings: dict) -> tuple[str, int]:
    """An MLT document that plays a clip's whole producer, as the project plays it, through vidstab measuring its
    motion into `out`. Returns it and the producer's last frame."""
    rate = project.rate
    root = ET.Element("mlt", LC_NUMERIC="C", producer="measure")
    ET.SubElement(root, "profile", description=f"{project.width}x{project.height}", width=str(project.width),
                  height=str(project.height), progressive="1", sample_aspect_num="1", sample_aspect_den="1",
                  display_aspect_num=str(project.width), display_aspect_den=str(project.height),
                  frame_rate_num=str(rate.numerator), frame_rate_den=str(rate.denominator), colorspace="709")
    _producer(root, clip, rate, location, False)
    last = max(0, int(clip.facts.duration * rate / clip.speed) - 1)
    pl = ET.SubElement(root, "playlist", id="measure")
    entry = ET.SubElement(pl, "entry", producer=f"p_{clip.id}", **{"in": "0", "out": str(last)})
    _service(entry, "filter", Service("vidstab", {"analyze": 1, "filename": out, **settings}), **{"in": 0, "out": last})
    return ET.tostring(root, encoding="unicode"), last
