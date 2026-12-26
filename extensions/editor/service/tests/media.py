"""Test media made with ffmpeg: a clip whose brightness tells which frame it is, flat colours, a tone, shots."""
import shutil
import subprocess
from pathlib import Path

import pytest

needs_tools = pytest.mark.skipif(not (shutil.which("melt") and shutil.which("ffmpeg")), reason="melt and ffmpeg are needed")


def make(folder: Path) -> dict[str, str]:
    def ff(name, *args):
        path = folder / name
        if not path.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", *args, str(path)], check=True)
        return str(path)
    return {
        # 4 s at 30 fps, 64x48, frame N has brightness 16 + 1.5 N, with a tone
        "ramp": ff("ramp.mp4", "-f", "lavfi", "-i", "nullsrc=s=64x48:r=30:d=4,geq=lum='16+N*1.5':cb=128:cr=128", "-f", "lavfi",
                   "-i", "sine=frequency=440:duration=4", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"),
        "gray": ff("gray.mp4", "-f", "lavfi", "-i", "color=c=0xC8C8C8:s=64x48:r=30:d=4", "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                   "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"),
        "tall": ff("tall.mp4", "-f", "lavfi", "-i", "color=c=white:s=24x48:r=25:d=4", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p"),
        "tone": ff("tone.m4a", "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-c:a", "aac"),
        "picture": ff("picture.png", "-f", "lavfi", "-i", "color=c=blue:s=40x30", "-frames:v", "1"),
        # for the effects: a gradient dark at the left, sharp edges, noise, a deep hum
        "grad": ff("grad.mp4", "-f", "lavfi", "-i", "nullsrc=s=64x48:r=30:d=1,geq=lum='X*255/W':cb=128:cr=128", "-c:v", "libx264", "-qp", "0",
                   "-pix_fmt", "yuv420p"),
        # a camera shaking over a test picture, about 10 pixels from one frame to the next
        "shaky": ff("shaky.mp4", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=30:d=3", "-vf",
                    "crop=256:192:x='32+9*sin(n*0.7)+4*sin(n*3.1)':y='24+7*cos(n*0.9)+3*sin(n*2.3)'", "-c:v", "libx264", "-qp", "0",
                    "-pix_fmt", "yuv420p"),
        "edges_big": ff("edges_big.mp4", "-f", "lavfi", "-i", "testsrc2=s=256x192:r=30:d=1", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p"),
        "edges": ff("edges.mp4", "-f", "lavfi", "-i", "testsrc2=s=64x48:r=30:d=1", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p"),
        "noisy": ff("noisy.mp4", "-f", "lavfi", "-i", "color=c=0x808080:s=64x48:r=30:d=1,noise=alls=12:allf=t", "-c:v", "libx264", "-qp", "0",
                    "-pix_fmt", "yuv420p"),
        "hum": ff("hum.mp4", "-f", "lavfi", "-i", "color=c=gray:s=64x48:r=30:d=1", "-f", "lavfi", "-i", "sine=frequency=60:duration=1",
                  "-f", "lavfi", "-i", "sine=frequency=8000:duration=1", "-filter_complex", "[1][2]amix=inputs=2[a]", "-map", "0", "-map", "[a]",
                  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"),
        "white": ff("white.mp4", "-f", "lavfi", "-i", "color=c=white:s=64x48:r=30:d=1", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p"),
        # three shots of a second each: red, green, blue
        "shots": ff("shots.mp4", "-f", "lavfi", "-i", "color=c=red:s=64x48:r=30:d=1", "-f", "lavfi", "-i", "color=c=green:s=64x48:r=30:d=1",
                    "-f", "lavfi", "-i", "color=c=blue:s=64x48:r=30:d=1", "-filter_complex", "[0][1][2]concat=n=3:v=1:a=0",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p"),
    }


def brightness(path: str, w: int = 8, h: int = 6) -> list[float]:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    n = w * h
    return [sum(raw[i:i + n]) / n for i in range(0, len(raw), n)]


def frames_shown(path: str, ramp: str) -> list[int | None]:
    """Which frame of the ramp clip each frame of a render shows (None: black)."""
    src = brightness(ramp)
    return [None if b < src[0] - 3 else min(range(len(src)), key=lambda i: abs(src[i] - b)) for b in brightness(path)]


def frames(path: str, w: int = 64, h: int = 48):
    """Every frame of a video as grey levels, one numpy array each."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(float)


def sound(path: str, rate: int = 48000):
    """A video's sound, mono, as numpy floats."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)
