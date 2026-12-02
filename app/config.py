"""Settings, all from environment variables (see .env.example)."""
import os
from dataclasses import dataclass, field
from pathlib import Path


def _bool(v: str | None, default: bool) -> bool:
    if v is None or v == "":
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def _list(v: str | None, default: list[str]) -> list[str]:
    if not v:
        return default
    return [p.strip() for p in v.split(",") if p.strip()]


@dataclass
class Settings:
    # folders to scan, recursively (default: ComfyUI's output/)
    scan_dirs: list[Path] = field(default_factory=list)
    # where the mover puts sorted images
    sorted_dir: Path = Path("/images/sorted")
    # sqlite database + thumbnail cache
    data_dir: Path = Path("/data")
    # folder names never scanned (anywhere in the tree)
    exclude_names: list[str] = field(default_factory=list)
    # the mover leaves files younger than this alone (ComfyUI may still be writing them)
    min_age_seconds: int = 10
    # background scan every N minutes from the web server (0 = off)
    auto_scan_minutes: int = 0
    # also run the mover after each automatic scan
    auto_move: bool = False
    port: int = 8765
    host: str = "0.0.0.0"
    # ComfyUI's address, for sending new jobs
    comfy_url: str = "http://127.0.0.1:8188"
    # ComfyUI's folder (inside the container: the mounted /comfyui); None when only SCAN_DIRS is set
    comfy_dir: Path | None = None
    # ComfyShelf's workflows, one folder per model family (ComfyUI's user/default/workflows/shelf)
    shelf_dir: Path | None = None
    # automatic scores (aesthetic, prompt match) in a low-priority background process
    scores: bool = True
    score_threads: int = 4
    # aesthetic score -> predicted stars: below the 1st cut 1 star, ..., above the 4th 5 stars
    star_cuts: list[float] = field(default_factory=lambda: [4.5, 5.2, 5.8, 6.4])

    @property
    def db_path(self) -> Path:
        return self.data_dir / "comfyshelf.sqlite"

    @property
    def thumb_dir(self) -> Path:
        return self.data_dir / "thumbs"

    @property
    def models_dir(self) -> Path:  # the scorer's weights
        return self.data_dir / "models"


def load() -> Settings:
    comfy_dir = Path(os.environ["COMFYUI_DIR"]) if os.environ.get("COMFYUI_DIR") else None
    # images: ComfyUI's output folder, unless SCAN_DIRS says otherwise (tests, or ComfyUI's --output-directory)
    default_scan = [str(comfy_dir / "output")] if comfy_dir else ["/images"]
    scan_dirs = [Path(p) for p in _list(os.environ.get("SCAN_DIRS"), default_scan)]
    shelf = os.environ.get("SHELF_DIR") or (str(comfy_dir / "user" / "default" / "workflows" / "shelf") if comfy_dir else "")
    sorted_dir = os.environ.get("SORTED_DIR") or str(scan_dirs[0] / os.environ.get("SORTED_SUBDIR", "sorted"))
    s = Settings(
        scan_dirs=scan_dirs,
        sorted_dir=Path(sorted_dir),
        data_dir=Path(os.environ.get("DATA_DIR_IN_CONTAINER") or os.environ.get("APP_DATA_DIR") or "/data"),
        exclude_names=_list(os.environ.get("EXCLUDE_DIRS"), []),
        min_age_seconds=int(os.environ.get("MIN_AGE_SECONDS", "10")),
        auto_scan_minutes=int(os.environ.get("AUTO_SCAN_MINUTES", "0")),
        auto_move=_bool(os.environ.get("AUTO_MOVE"), False),
        port=int(os.environ.get("APP_PORT", "8765")),
        host=os.environ.get("APP_HOST", "0.0.0.0"),
        comfy_url=os.environ.get("COMFY_URL", "http://127.0.0.1:8188"),
        comfy_dir=comfy_dir,
        shelf_dir=Path(shelf) if shelf else None,
        scores=_bool(os.environ.get("SCORES"), True),
        score_threads=int(os.environ.get("SCORE_THREADS", "4")),
        star_cuts=[float(x) for x in _list(os.environ.get("STAR_CUTS"), ["4.5", "5.2", "5.8", "6.4"])],
    )
    if len(s.star_cuts) != 4 or s.star_cuts != sorted(s.star_cuts):
        raise ValueError("STAR_CUTS: four rising numbers, e.g. 4.5,5.2,5.8,6.4")
    s.data_dir.mkdir(parents=True, exist_ok=True)
    s.thumb_dir.mkdir(parents=True, exist_ok=True)
    return s
