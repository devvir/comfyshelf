"""The renderer port made with `melt`: the project is compiled to MLT XML in a working folder and rendered by a melt
process, whose progress lines are read as it goes. Encoding settings are given by whoever builds it, so a host can
choose a hardware encoder."""
import os
import re
import subprocess
import tempfile
import time
from fractions import Fraction
from typing import Callable

from ...domain.model import Clip, Project
from ...ports import Cancel, Cancelled, Preparation, Progress, Target
from .compile import Lumas, measuring_xml, to_xml
from .effects import FILTERS, MEASURES
from .motion import Motion
from .transitions import BUILDERS

FINAL = {"vcodec": "libx264", "crf": "18", "preset": "medium", "pix_fmt": "yuv420p", "acodec": "aac", "ab": "192k",
         "movflags": "+faststart"}
PREVIEW = {"vcodec": "libx264", "crf": "26", "preset": "ultrafast", "pix_fmt": "yuv420p", "acodec": "aac", "ab": "128k"}
PERCENT = re.compile(rb"percentage:\s*(\d+)")
NOISE = (b"LADSPA", b"Current Frame", b"deprecated pixel format")


# melt's environment. Qt's filters (Transform) draw off screen, with no display; MLT's Qt module still refuses to load
# unless DISPLAY is set, though nothing connects to it.
MELT_ENV = {**os.environ, "LC_ALL": "C", "QT_QPA_PLATFORM": "offscreen", "DISPLAY": os.environ.get("DISPLAY") or ":0"}


class MeltRenderer:
    effects = frozenset(FILTERS)
    transitions = frozenset(BUILDERS)

    def __init__(self, work: str, *, melt: str = "melt", blend: str = "frei0r.cairoblend", threads: int = 1,
                 final: dict | None = None, preview: dict | None = None):
        """work: a folder for the compiled projects and luma maps. threads: frames rendered at once (melt's real_time).
        final, preview: avformat consumer settings for exports and for preview sections."""
        self.work, self.melt, self.blend, self.threads = work, melt, blend, max(1, threads)
        self.final, self.preview = final or FINAL, preview or PREVIEW
        self.lumas = Lumas(os.path.join(work, "lumas"))
        self.motion = Motion(os.path.join(work, "motion"))
        os.makedirs(work, exist_ok=True)

    def preparations(self, project: Project, locate: Callable[[str], str]) -> list[Preparation]:
        """Each clip whose effects need its motion measured (Stabilise), and is not measured yet with those settings."""
        out: dict[str, Preparation] = {}
        for t in project.tracks:
            if t.kind != "video":
                continue
            for c in t.clips:
                if c.held or not c.facts.duration or not c.facts.has_video:
                    continue
                for e in c.effects:
                    if e.kind not in MEASURES:
                        continue
                    settings = MEASURES[e.kind](dict(e.params))
                    try:
                        location = locate(c.media)
                        key = self.motion.key(location, project, c, settings)
                    except (KeyError, OSError, LookupError):  # a missing source: the render itself says so
                        continue
                    if key not in out and not self.motion.has(key):
                        out[key] = Preparation(key, "Measure camera shake",
                                               lambda progress, cancel, c=c, location=location, key=key, settings=settings:
                                               self._measure(project, c, location, key, settings, progress, cancel))
        return list(out.values())

    def _measure(self, project: Project, clip: Clip, location: str, key: str, settings: dict, progress: Progress, cancel: Cancel) -> None:
        final = self.motion.path(key)
        tmp = final + f".{os.getpid()}.part"
        xml, last = measuring_xml(project, clip, location, tmp, settings)
        # one frame at a time, in order: vid.stab measures each frame against the one before
        self._melt(xml, 0, last, "avformat:/dev/null", {"f": "null", "vcodec": "rawvideo", "an": "1"}, 1, tmp, progress, cancel)
        os.replace(tmp, final)

    def _motion_at(self, project: Project, locate: Callable[[str], str]):
        def find(clip: Clip, settings: dict, scale: float) -> str | None:
            try:
                key = self.motion.key(locate(clip.media), project, clip, settings)
            except (KeyError, OSError, LookupError):
                return None
            return self.motion.at_scale(key, scale) if self.motion.has(key) else None
        return find

    def render(self, project: Project, locate: Callable[[str], str], target: Target, progress: Progress, cancel: Cancel) -> None:
        end = project.duration if target.end is None else target.end
        if end <= target.start:
            raise RuntimeError("There is nothing to render in that part of the timeline.")
        settings = dict(self.preview if target.quality == "preview" else self.final)
        if target.container == "ts":
            settings.update({"f": "mpegts", "muxdelay": "0", "muxpreload": "0", "output_ts_offset": f"{float(target.offset):.6f}"})
            settings.pop("movflags", None)
        size = self._size(project, target.width) if target.width else None
        self._run(project, locate, target.start, end - 1, target.location, settings, progress, cancel, size)

    def frame(self, project: Project, locate: Callable[[str], str], at: int, width: int, out: str) -> None:
        picture = {"vcodec": "png", "pix_fmt": "rgb24"} if out.lower().endswith(".png") else {"vcodec": "mjpeg", "pix_fmt": "yuvj420p"}
        settings = {**picture, "progressive": "1", "an": "1"}
        self._run(project, locate, at, at, out, settings, lambda _: None, _Never(), self._size(project, width))

    @staticmethod
    def _size(project: Project, width: int) -> tuple[int, int]:
        w = max(16, min(width, project.width)) // 2 * 2
        h = max(16, round(Fraction(w * project.height, project.width))) // 2 * 2
        return w, h

    def _run(self, project, locate, first: int, last: int, out: str, settings: dict, progress: Progress, cancel: Cancel,
             size: tuple[int, int] | None = None) -> None:
        # The size is the profile's, written in the document: not the consumer's width and height, which melt 7.30
        # mishandles (its audio encoder fails where a source's sound ends).
        document = to_xml(project, locate, self.lumas, self.blend, size, self._motion_at(project, locate))
        self._melt(document, first, last, f"avformat:{out}", settings, self.threads, out, progress, cancel)

    def _melt(self, document: str, first: int, last: int, consumer: str, settings: dict, threads: int, out: str,
              progress: Progress, cancel: Cancel) -> None:
        """Runs melt on a document from frame `first` to `last`; `out` is the file it must leave behind."""
        fd, xml = tempfile.mkstemp(suffix=".mlt", dir=self.work)
        with os.fdopen(fd, "w") as f:
            f.write(document)
        args = [self.melt, "-progress", xml, f"in={first}", f"out={last}", "-consumer", consumer,
                f"real_time=-{threads}", *(f"{k}={v}" for k, v in settings.items())]
        err = bytearray()
        try:
            proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                    env=MELT_ENV)
            os.set_blocking(proc.stderr.fileno(), False)
            while True:
                chunk = proc.stderr.read() or b""
                if chunk:
                    err += chunk
                    found = PERCENT.findall(chunk)
                    if found:
                        progress(min(int(found[-1]), 100) / 100)
                if cancel.cancelled:
                    proc.terminate()
                    proc.wait(10)
                    raise Cancelled()
                if proc.poll() is not None:
                    err += proc.stderr.read() or b""
                    break
                time.sleep(0.05)
            if proc.returncode != 0 or not os.path.exists(out) or os.path.getsize(out) == 0:
                raise RuntimeError(self._failure(err))
            progress(1.0)
        except BaseException:
            if os.path.exists(out):
                os.remove(out)
            raise
        finally:
            os.remove(xml)

    @staticmethod
    def _failure(err: bytes) -> str:
        lines = [x.strip() for x in err.replace(b"\r", b"\n").split(b"\n")]
        useful = [x.decode(errors="replace") for x in lines if x and not any(n in x for n in NOISE)]
        return "The render failed: " + (useful[-1] if useful else "melt stopped without saying why.")


class _Never:
    cancelled = False
