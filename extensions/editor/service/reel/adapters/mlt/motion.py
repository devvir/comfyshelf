"""Camera motion measured in clips to steady, kept in a folder.

One file per source, way of playing it (speed, direction) and measuring settings, at the project's size and frame
rate: the frames are numbered as the clip's producer gives them. Motion is in pixels, and MLT's vidstab filter does
not scale it, so a render at a smaller size (a preview) reads a copy with the motion scaled to that size."""
import hashlib
import json
import os
import re

from ...domain.model import Clip, Project

LOCAL_MOTION = re.compile(r"\(LM ([^)]*)\)")


class Motion:
    def __init__(self, folder: str):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)

    def key(self, location: str, project: Project, clip: Clip, measure: dict) -> str:
        """Names what was measured. A changed source file (same path, new content) gets a new key."""
        st = os.stat(location)
        what = [os.path.realpath(location), st.st_size, st.st_mtime_ns, project.width, project.height, str(project.rate),
                str(clip.speed), clip.reversed, sorted(measure.items())]
        return "motion-" + hashlib.sha1(json.dumps(what).encode()).hexdigest()[:24]

    def path(self, key: str) -> str:
        return os.path.join(self.folder, key + ".trf")

    def has(self, key: str) -> bool:
        return os.path.exists(self.path(key))

    def at_scale(self, key: str, scale: float) -> str:
        """The measured motion for a render at `scale` of the project's size (1 for the project's own)."""
        if scale >= 1:
            return self.path(key)
        scaled = os.path.join(self.folder, f"{key}@{round(scale * 10000)}.trf")
        if not os.path.exists(scaled):
            with open(self.path(key)) as f:
                text = f.read()

            def local(m: re.Match) -> str:  # (LM vx vy x y size contrast match): the first five are pixels
                v = m.group(1).split()
                return "(LM " + " ".join([str(round(int(x) * scale)) for x in v[:5]] + v[5:]) + ")"
            tmp = scaled + f".{os.getpid()}.tmp"
            with open(tmp, "w") as f:
                f.write(LOCAL_MOTION.sub(local, text))
            os.replace(tmp, scaled)
        return scaled
