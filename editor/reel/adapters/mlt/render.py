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

from ...domain.model import Project
from ...ports import Cancel, Cancelled, Progress, Target
from .compile import Lumas, to_xml
from .effects import FILTERS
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
        os.makedirs(work, exist_ok=True)

    def render(self, project: Project, locate: Callable[[str], str], target: Target, progress: Progress, cancel: Cancel) -> None:
        end = project.duration if target.end is None else target.end
        if end <= target.start:
            raise RuntimeError("There is nothing to render in that part of the timeline.")
        settings = dict(self.preview if target.quality == "preview" else self.final)
        if target.container == "ts":
            settings.update({"f": "mpegts", "muxdelay": "0", "muxpreload": "0", "output_ts_offset": f"{float(target.offset):.6f}"})
            settings.pop("movflags", None)
        if target.width:
            settings.update(self._size(project, target.width))
        self._run(project, locate, target.start, end - 1, target.location, settings, progress, cancel)

    def frame(self, project: Project, locate: Callable[[str], str], at: int, width: int, out: str) -> None:
        picture = {"vcodec": "png", "pix_fmt": "rgb24"} if out.lower().endswith(".png") else {"vcodec": "mjpeg", "pix_fmt": "yuvj420p"}
        settings = {**picture, "progressive": "1", "an": "1", **self._size(project, width)}
        self._run(project, locate, at, at, out, settings, lambda _: None, _Never())

    @staticmethod
    def _size(project: Project, width: int) -> dict:
        w = max(16, min(width, project.width)) // 2 * 2
        h = max(16, round(Fraction(w * project.height, project.width))) // 2 * 2
        return {"width": str(w), "height": str(h)}

    def _run(self, project, locate, first: int, last: int, out: str, settings: dict, progress: Progress, cancel: Cancel) -> None:
        fd, xml = tempfile.mkstemp(suffix=".mlt", dir=self.work)
        with os.fdopen(fd, "w") as f:
            size = (int(settings["width"]), int(settings["height"])) if "width" in settings else None
            f.write(to_xml(project, locate, self.lumas, self.blend, size))
        args = [self.melt, "-progress", xml, f"in={first}", f"out={last}", "-consumer", f"avformat:{out}",
                f"real_time=-{self.threads}", *(f"{k}={v}" for k, v in settings.items())]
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
