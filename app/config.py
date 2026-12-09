"""Where things are, from environment variables (see .env.example)."""
import os
from dataclasses import dataclass, field
from pathlib import Path


def _list(v: str | None, default: list[str]) -> list[str]:
    if not v:
        return default
    return [p.strip() for p in v.split(",") if p.strip()]


STAGING = ".staging"  # under output/: the engine writes there, ComfyShelf files from there


@dataclass
class Settings:
    """Where things are (the container's paths and port). What the app does is in prefs.py (the gear)."""
    # folders to scan, recursively (default: ComfyUI's output/)
    scan_dirs: list[Path] = field(default_factory=list)
    # sqlite database + thumbnail cache
    data_dir: Path = Path("/data")
    port: int = 8764  # the API; the page is served by the web app (PORT)
    host: str = "0.0.0.0"
    # ComfyUI's folder (inside the container: the mounted /comfyui); None when only SCAN_DIRS is set
    comfy_dir: Path | None = None
    # ComfyShelf's workflows, one folder per model family (ComfyUI's user/default/workflows/shelf)
    shelf_dir: Path | None = None
    # scanned, never changed (images made before, mounted read-only): READ_ONLY_DIRS
    read_only: tuple[Path, ...] = ()

    @property
    def db_path(self) -> Path:
        return self.data_dir / "comfyshelf.sqlite"

    @property
    def thumb_dir(self) -> Path:
        return self.data_dir / "thumbs"

    @property
    def staging_dir(self) -> Path:
        """Where the engine writes new images (output/.staging): the one folder watched every second."""
        return self.scan_dirs[0] / STAGING

    @property
    def move_dirs(self) -> list[Path]:
        """The scanned folders the mover may sort (all but the read-only ones)."""
        return [d for d in self.scan_dirs if d not in self.read_only]

    @property
    def models_dir(self) -> Path:  # the scorer's weights
        return self.data_dir / "models"


def load() -> Settings:
    comfy_dir = Path(os.environ["COMFYUI_DIR"]) if os.environ.get("COMFYUI_DIR") else None
    # images: ComfyUI's output folder, unless SCAN_DIRS says otherwise (tests, or ComfyUI's --output-directory)
    default_scan = [str(comfy_dir / "output")] if comfy_dir else ["/images"]
    shelf = os.environ.get("SHELF_DIR") or (str(comfy_dir / "user" / "default" / "workflows" / "shelf") if comfy_dir else "")
    s = Settings(
        scan_dirs=[Path(p) for p in _list(os.environ.get("SCAN_DIRS"), default_scan)],
        data_dir=Path(os.environ.get("DATA_DIR_IN_CONTAINER") or os.environ.get("APP_DATA_DIR") or "/data"),
        port=int(os.environ.get("APP_PORT", "8764")),
        host=os.environ.get("APP_HOST", "0.0.0.0"),
        comfy_dir=comfy_dir,
        shelf_dir=Path(shelf) if shelf else None,
        read_only=tuple(Path(p) for p in _list(os.environ.get("READ_ONLY_DIRS"), [])),
    )
    s.data_dir.mkdir(parents=True, exist_ok=True)
    try:
        s.data_dir.chmod(0o700)  # the app's own data (the database, its keys, the thumbnails): its owner's alone
    except OSError:  # not ours to change (a mounted folder with its own rules)
        pass
    s.thumb_dir.mkdir(parents=True, exist_ok=True)
    return s
