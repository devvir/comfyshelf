"""Rendered previews and pictures kept in a folder up to a size; the least recently used go first."""
import hashlib
import os
import threading
import uuid


class DiskCache:
    def __init__(self, folder: str, limit_bytes: int):
        self.folder, self.limit = folder, limit_bytes
        self.scratch_folder = os.path.join(folder, "scratch")
        os.makedirs(self.scratch_folder, exist_ok=True)
        self.lock = threading.Lock()
        for f in os.listdir(self.scratch_folder):  # what a stopped render left
            os.remove(os.path.join(self.scratch_folder, f))

    def _path(self, key: str, suffix: str = "") -> str:
        h = hashlib.sha256(key.encode()).hexdigest()
        return os.path.join(self.folder, h[:2], h + suffix)

    def get(self, key: str) -> str | None:
        d = os.path.dirname(self._path(key))
        name = os.path.basename(self._path(key))
        if not os.path.isdir(d):
            return None
        hit = next((os.path.join(d, f) for f in os.listdir(d) if f.split(".")[0] == name), None)
        if hit:
            os.utime(hit)
        return hit

    def put(self, key: str, location: str) -> str:
        path = self._path(key, os.path.splitext(location)[1])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.replace(location, path)
        self._prune()
        return path

    def scratch(self, suffix: str) -> str:
        return os.path.join(self.scratch_folder, uuid.uuid4().hex + suffix)

    def _prune(self) -> None:
        with self.lock:
            files = []
            for root, _, names in os.walk(self.folder):
                if root == self.scratch_folder:
                    continue
                for n in names:
                    st = os.stat(os.path.join(root, n))
                    files.append((st.st_mtime, st.st_size, os.path.join(root, n)))
            total = sum(f[1] for f in files)
            for _, size, path in sorted(files):
                if total <= self.limit:
                    break
                os.remove(path)
                total -= size
