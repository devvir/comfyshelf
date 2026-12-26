"""Media in folders: a media id is "<folder name>:<path inside it>", for folders the host names. Finished renders are
written to one of them. Nothing outside the named folders can be read through it."""
import os
import urllib.parse
import uuid


class FolderMedia:
    def __init__(self, folders: dict[str, str], deliver_to: str, subfolder: str = ""):
        """folders: name -> path. deliver_to: the name of the folder finished renders go to, under `subfolder`."""
        self.folders = {k: os.path.realpath(v) for k, v in folders.items()}
        self.deliver_to, self.subfolder = deliver_to, subfolder
        self.partial = os.path.join(self.folders[deliver_to], subfolder, ".partial")
        os.makedirs(self.partial, exist_ok=True)

    def locate(self, media: str) -> str:
        name, _, rel = media.partition(":")
        root = self.folders.get(name)
        if root is None or not rel:
            raise KeyError(media)
        path = os.path.realpath(os.path.join(root, rel))
        if os.path.commonpath([root, path]) != root or not os.path.isfile(path):
            raise KeyError(media)
        return path

    def scratch(self, suffix: str) -> str:
        return os.path.join(self.partial, uuid.uuid4().hex + suffix)

    def deliver(self, location: str, name: str, folder: str = "") -> str:
        safe = _safe(name) or "edit.mp4"
        parts = [p for p in folder.replace("\\", "/").split("/") if p]
        if any(p in (".", "..") for p in parts):
            raise ValueError("A delivery folder must stay inside the delivery folder.")
        folder = os.path.join(self.folders[self.deliver_to], self.subfolder, *parts)
        os.makedirs(folder, exist_ok=True)
        path = _free(folder, safe)
        os.replace(location, path)
        return f"{self.deliver_to}:{os.path.relpath(path, self.folders[self.deliver_to])}"


class SoundFolder:
    """Sounds in a folder of the editor's own, one inside it for each space: "sounds:<space>/<name>"."""
    NAME = "sounds"  # the folder's name among FolderMedia's

    def __init__(self, root: str):
        self.root = os.path.realpath(root)
        os.makedirs(self.root, exist_ok=True)

    def all(self, space: str) -> list[str]:
        at = os.path.join(self.root, self._of(space))
        names = sorted(os.listdir(at), key=str.casefold) if os.path.isdir(at) else []
        return [f"{self.NAME}:{self._of(space)}/{n}" for n in names]

    def add(self, space: str, name: str, location: str) -> str:
        folder = os.path.join(self.root, self._of(space))
        os.makedirs(folder, exist_ok=True)
        path = _free(folder, _safe(name) or "sound")
        os.replace(location, path)
        return f"{self.NAME}:{self._of(space)}/{os.path.basename(path)}"

    def remove(self, space: str, media: str) -> None:
        if media not in self.all(space):
            raise KeyError(media)
        os.remove(os.path.join(self.root, media.partition(":")[2]))

    @staticmethod
    def _of(space: str) -> str:
        return urllib.parse.quote(space, safe="").replace(".", "%2E") or "_"


def _safe(name: str) -> str:
    return "".join(ch for ch in os.path.basename(name) if ch.isalnum() or ch in " ._-()").strip(" .")


def _free(folder: str, name: str) -> str:
    """Where a file of this name can go: beside the one there is, never over it."""
    stem, ext = os.path.splitext(name)
    path, n = os.path.join(folder, name), 1
    while os.path.exists(path):
        n += 1
        path = os.path.join(folder, f"{stem} {n}{ext}")
    return path
