"""Sound files given to a task (a voice, a song for a template that takes one): kept by ComfyShelf, per space, and
handed to the engine with the job that loads them (jobqueue.hand_in), as a library picture is.

The gallery holds pictures and videos, so a sound has no card: it is kept here under its content's hash, and New task
asks for it by that name."""
from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path

KINDS = (".mp3", ".wav", ".flac", ".ogg", ".opus", ".m4a", ".aac")
MOST = 200 * 1024 * 1024       # bytes: a song is a few megabytes; an hour of WAV is not what a template takes
KEPT_DAYS = 30                 # one not given to a task for this long is removed
_ID = re.compile(r"^[0-9a-f]{16}\.[a-z0-9]{2,5}$")


class NotKept(ValueError):
    pass


def folder(settings, profile: int) -> Path:
    return settings.data_dir / "sounds" / str(profile)


def keep(settings, profile: int, name: str, data: bytes) -> str:
    """A sound file kept: its id (hash and extension). The same file given again is the same one."""
    suffix = Path(name or "").suffix.lower()
    if suffix not in KINDS:
        raise NotKept("This is not a sound file ComfyShelf takes. Use MP3, WAV, FLAC, OGG, Opus, M4A or AAC.")
    if not data:
        raise NotKept("The file is empty.")
    if len(data) > MOST:
        raise NotKept(f"The file is larger than {MOST // (1024 * 1024)} MB.")
    d = folder(settings, profile)
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{hashlib.sha256(data).hexdigest()[:16]}{suffix}"
    if f.is_file():
        f.touch()
    else:
        tmp = f.with_name(f".{f.name}.part")
        tmp.write_bytes(data)
        tmp.replace(f)
    _trim(d, keep=f)
    return f.name


def path(settings, profile: int, sound: str) -> Path | None:
    """The file of a sound of this space, by its id; None: not one, or removed since."""
    if not isinstance(sound, str) or not _ID.match(sound):
        return None
    f = folder(settings, profile) / sound
    if not f.is_file():
        return None
    f.touch()  # in use: kept longer
    return f


def upload_name(sound: str) -> str:
    """Its name in an engine's input folder: says what it holds, so one there already is not sent again."""
    return f"shelf-sound-{sound}"


def _trim(d: Path, keep: Path) -> None:
    old = time.time() - KEPT_DAYS * 86400
    for f in d.iterdir():
        try:
            if f != keep and f.is_file() and f.stat().st_mtime < old:
                f.unlink()
        except OSError:
            pass
