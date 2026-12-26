"""Probing and pictures of sources with FFmpeg's own tools (ffprobe, ffmpeg), run as processes."""
import json
import os
import subprocess
from array import array
from fractions import Fraction

from ..domain.media import SourceFacts
from ..domain.time import rate_of

STILL_CODECS = {"png", "mjpeg", "webp", "bmp", "tiff", "gif", "jpegxl", "avif"}


class FFprobe:
    def __init__(self, ffprobe: str = "ffprobe"):
        self.ffprobe = ffprobe

    def probe(self, location: str) -> SourceFacts:
        run = subprocess.run([self.ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", location],
                             capture_output=True, timeout=60)
        if run.returncode != 0:
            raise ValueError("it is not a video, sound or picture file that can be read.")
        info = json.loads(run.stdout or b"{}")
        streams = info.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
        audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
        if not video and not audio:
            raise ValueError("it has neither picture nor sound.")
        duration = info.get("format", {}).get("duration")
        still = video is not None and audio is None and (video.get("codec_name") in STILL_CODECS and int(video.get("nb_frames") or 1) <= 1)
        if still:
            return SourceFacts("image", None, None, *self._size(video))
        if not duration:
            raise ValueError("its length cannot be read.")
        length = Fraction(duration).limit_denominator(1_000_000)
        if not video:
            return SourceFacts("audio", length, None, has_audio=True)
        rate = next((rate_of(r) for r in (video.get("avg_frame_rate"), video.get("r_frame_rate")) if r and r not in ("0/0", "0/1")), None)
        return SourceFacts("video", length, rate, *self._size(video), has_audio=audio is not None)

    @staticmethod
    def _size(video: dict) -> tuple[int, int]:
        w, h = int(video.get("width") or 0), int(video.get("height") or 0)
        turns = [abs(int(float(d.get("rotation", 0)))) for d in video.get("side_data_list", []) if "rotation" in d]
        return (h, w) if turns and turns[0] % 180 == 90 else (w, h)


class FFmpegStills:
    def __init__(self, ffmpeg: str = "ffmpeg"):
        self.ffmpeg = ffmpeg

    def still(self, location: str, at: Fraction, width: int, out: str) -> None:
        picture = ["-vf", f"scale={int(width)}:-2", "-q:v", "4"]
        if os.path.exists(out):
            os.remove(out)
        run = subprocess.run([self.ffmpeg, "-v", "error", "-y", "-ss", f"{float(at):.6f}", "-i", location, "-frames:v", "1",
                              *picture, out], capture_output=True, timeout=60)
        if not _made(out):
            # At or after the last frame there is nothing to seek to (the end of a clip's source): the last frame is
            # what is shown there. -update keeps writing each frame of the last second over the file.
            run = subprocess.run([self.ffmpeg, "-v", "error", "-y", "-sseof", "-1", "-i", location, *picture, "-update", "1", out],
                                 capture_output=True, timeout=60)
        if not _made(out):
            said = run.stderr.decode(errors="replace").strip().splitlines()
            raise RuntimeError("A picture of the source could not be made" + (f": {said[-1]}" if said else "."))

    def peaks(self, location: str, per_second: int) -> list[float]:
        """Loudness from a low-rate mono decode, read as it streams so a long file never sits in memory."""
        bucket = 100
        proc = subprocess.Popen([self.ffmpeg, "-v", "error", "-i", location, "-vn", "-ac", "1", "-ar", str(per_second * bucket),
                                 "-f", "f32le", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        out, rest = [], b""
        size = 4 * bucket
        while True:
            chunk = proc.stdout.read(size * 256)
            if not chunk:
                break
            rest += chunk
            whole = len(rest) // size * size
            samples = array("f", rest[:whole])
            rest = rest[whole:]
            out += [min(1.0, max(abs(x) for x in samples[i:i + bucket])) for i in range(0, len(samples), bucket)]
        if len(rest) >= 4:
            samples = array("f", rest[:len(rest) // 4 * 4])
            out.append(min(1.0, max(abs(x) for x in samples)))
        proc.wait()
        return out


def _made(path: str) -> bool:
    return os.path.exists(path) and os.path.getsize(path) > 0
