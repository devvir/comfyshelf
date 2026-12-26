"""The composition root: reads the settings from the environment, builds every adapter, the editor and its HTTP API,
and serves it. This is the only place that knows which adapters are used.

Settings (environment):
  REEL_DATA         a folder of its own: projects, the sounds people bring, the preview cache, working files
  REEL_FOLDERS      the media folders it may read, as name=path pairs separated by ";" ("library=/media")
  REEL_DELIVER      where finished renders go: a folder name from REEL_FOLDERS, optionally with a subfolder
                    ("library/edits")
  REEL_CACHE_GB     the preview cache's size (default 10)
  REEL_THREADS      frames rendered at once (default 2)
  REEL_FINAL        consumer settings for exports, as JSON (default: H.264, CRF 18)
  REEL_PREVIEW      consumer settings for previews, as JSON (default: H.264, ultrafast)
  REEL_BLEND        the MLT transition that draws one video track over another (default frei0r.cairoblend)
  REEL_TOKEN        if set, every request must carry it as a bearer token
  REEL_HOST, REEL_PORT   where it listens (default 127.0.0.1:8290)
"""
import json
import os

from .adapters.disk_cache import DiskCache
from .adapters.ffmpeg import FFmpegStills, FFprobe
from .adapters.folders import FolderMedia, SoundFolder
from .adapters.mlt.render import MeltRenderer
from .adapters.runtime import Broadcast, RandomIds, ThreadWorkers
from .adapters.shots import SceneDetectShots
from .adapters.sqlite_projects import SqliteProjects
from .api import build
from .service import Editor


def folders(spec: str) -> dict[str, str]:
    pairs = [p.split("=", 1) for p in spec.split(";") if "=" in p]
    if not pairs:
        raise SystemExit("REEL_FOLDERS must name at least one media folder, as name=path.")
    return {k.strip(): v.strip() for k, v in pairs}


def app_from_env(env=os.environ):
    data = env.get("REEL_DATA")
    if not data:
        raise SystemExit("REEL_DATA must be set.")
    os.makedirs(data, exist_ok=True)
    media_folders = folders(env.get("REEL_FOLDERS", ""))
    deliver, _, sub = env.get("REEL_DELIVER", next(iter(media_folders))).partition("/")
    if deliver not in media_folders:
        raise SystemExit("REEL_DELIVER must start with one of the folder names in REEL_FOLDERS.")
    sounds = SoundFolder(os.path.join(data, "sounds"))
    threads = int(env.get("REEL_THREADS", "2"))
    events = Broadcast()
    editor = Editor(
        projects=SqliteProjects(os.path.join(data, "projects.db")),
        media=FolderMedia({**media_folders, sounds.NAME: sounds.root}, deliver, sub),
        sounds=sounds,
        prober=FFprobe(),
        renderer=MeltRenderer(os.path.join(data, "work"), threads=threads, blend=env.get("REEL_BLEND", "frei0r.cairoblend"),
                              final=json.loads(env["REEL_FINAL"]) if env.get("REEL_FINAL") else None,
                              preview=json.loads(env["REEL_PREVIEW"]) if env.get("REEL_PREVIEW") else None),
        stills=FFmpegStills(),
        shots=SceneDetectShots(),
        cache=DiskCache(os.path.join(data, "cache"), int(float(env.get("REEL_CACHE_GB", "10")) * 1024 ** 3)),
        ids=RandomIds(),
        events=events,
        workers=ThreadWorkers(render=1, analyse=1, preview=max(1, threads)),
    )
    return build(editor, events.listen, events.stop, token=env.get("REEL_TOKEN") or None)


def main() -> None:
    import uvicorn
    uvicorn.run(app_from_env(), host=os.environ.get("REEL_HOST", "127.0.0.1"), port=int(os.environ.get("REEL_PORT", "8290")),
                log_level="warning")


if __name__ == "__main__":
    main()
