"""Model folders: where model files are kept, each with a role.

- The built-in folder (models/ in ComfyShelf's folder) is always there, and always a main one.
- Folders 2 and 3 are optional (./shelf folder N, set from Library > Models through the builder), usually on other drives.

Roles:
- main: ComfyUI loads from it. Each main may have a max size.
- archive: models pushed out of a full main, unused longest first. A model used from it is brought back to a main.
- backup: an archive that also keeps a copy of every model. A model pushed out of a full main is only deleted from
  the main once the backup holds the same content.

At most one folder is an archive or a backup: the store (app/archive.py moves models to and from it). ComfyUI lists
every folder, mains first, so a model in the store is never missing while its drive is mounted.

Folders 2 and 3 hold a marker (.comfyshelf-folder) whose id ./shelf keeps in .env (MODELSn_ID). A folder is reachable
only where that marker is: a drive that is not mounted leaves an empty folder, which is never filled."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

MARKER = ".comfyshelf-folder"
OLD_MARKER = ".comfyshelf-archive"  # an archive's, before model folders: read as the same
MOUNTS = {2: Path("/models2"), 3: Path("/models3")}  # where the API sees folders 2 and 3's drives (docker-compose.yml)
SLOTS = (2, 3)
MAIN, ARCHIVE, BACKUP = "main", "archive", "backup"
# the kinds of model folder ComfyUI has out of the box (engine/start.sh lists the same). Node packs add their own
# (ipadapter, facerestore_models, LLM...): kinds() counts every folder the built-in folder has too
KINDS = ("checkpoints", "diffusion_models", "unet", "loras", "vae", "text_encoders", "clip", "clip_vision", "upscale_models",
         "controlnet", "embeddings", "hypernetworks", "style_models", "gligen", "photomaker", "latent_upscale_models",
         "audio_encoders", "model_patches", "frame_interpolation", "sams", "ultralytics", "vae_approx")
STORES = (ARCHIVE, BACKUP)


@dataclass(frozen=True)
class Folder:
    slot: int        # 1: the built-in folder; 2 or 3
    role: str        # main | archive | backup
    path: Path       # where ComfyShelf sees it
    host: str        # as the machine names it (shown to the user)
    id: str = ""     # its marker's id (folders 2 and 3)

    @property
    def label(self) -> str:
        return "Built-in folder" if self.slot == 1 else f"Folder {self.slot}"

    def reachable(self) -> bool:
        """The built-in folder: there. Folders 2 and 3: their marker is, with the id ./shelf wrote."""
        if self.slot == 1:
            return self.path.is_dir()
        for m in (MARKER, OLD_MARKER):
            try:
                if (self.path / m).read_text().strip() == self.id:
                    return True
            except OSError:
                pass
        return False

    def max_bytes(self) -> int:
        """Its max size (0: none). Only mains have one."""
        if self.role != MAIN:
            return 0
        from . import prefs
        try:
            m = prefs.now().models
            gb = m.builtin.max_gb if self.slot == 1 else getattr(m, f"folder{self.slot}").max_gb
        except Exception:  # noqa: BLE001 - no settings (a bare database)
            return 0
        return int(gb) * 1_000_000_000


def kinds() -> set[str]:
    """The folders ComfyUI looks for directly in each model folder: its own, and every folder the built-in one has
    (node packs make theirs there). A file anywhere else in a folder is not a model ComfyUI can load."""
    out = set(KINDS)
    base = builtin_dir()
    try:
        out |= {p.name for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")} if base else set()
    except OSError:
        pass
    return out


def builtin_dir() -> Path | None:
    from . import context
    return context.comfy_client.models_dir if context.comfy_client else None


def extra(slot: int) -> Folder | None:
    """Folder 2 or 3, as .env sets it; None when it is not set."""
    fid = os.environ.get(f"MODELS{slot}_ID", "")
    if not fid:
        return None
    sub = os.environ.get(f"MODELS{slot}_SUB", "")
    role = os.environ.get(f"MODELS{slot}_ROLE", "") or MAIN
    return Folder(slot, role if role in (MAIN, *STORES) else MAIN, MOUNTS[slot] / sub if sub else MOUNTS[slot],
                  os.environ.get(f"MODELS{slot}_DIR", ""), fid)


def every() -> list[Folder]:
    """Every folder set, mains first (the order ComfyUI lists them in), then by slot."""
    base = builtin_dir()
    out = [Folder(1, MAIN, base, "models")] if base is not None else []
    out += [f for f in (extra(s) for s in SLOTS) if f]
    return sorted(out, key=lambda f: (f.role != MAIN, f.slot))


def mains() -> list[Folder]:
    return [f for f in every() if f.role == MAIN]


def has_model(name: str, kind: str | None = None) -> bool:
    """Whether a model file is where the engine reads it: in a main folder, under this kind's folder (vae, loras/sdxl),
    or under any kind's when none is given. What the disk says, whatever the engine's list of the folder says: the
    list kept here may be from before a download, and the engine reads the folder again when a job is queued."""
    for f in mains():
        try:
            if not f.reachable():
                continue
            if any((f.path / k / name).is_file() for k in ([kind] if kind else sorted(kinds()))):
                return True
        except OSError:
            continue
    return False


def store() -> Folder | None:
    """The archive or backup folder, if one is set."""
    return next((f for f in every() if f.role in STORES), None)


def holding(rel: str) -> Folder | None:
    """The first reachable main that has this file (as ComfyUI would load it)."""
    for f in mains():
        p = f.path / rel
        if f.reachable() and p.is_file() and not p.is_symlink():
            return f
    return None


def downloads() -> Folder | None:
    """The main new downloads go to: the one chosen in Settings when it is a main and reachable, else the first
    reachable main with room."""
    from . import prefs
    try:
        want = prefs.now().models.archiving.downloads_to
    except Exception:  # noqa: BLE001
        want = "auto"
    chosen = next((f for f in mains() if str(f.slot) == want and f.reachable()), None)
    return chosen or target(0)


def at(slot: int) -> Folder | None:
    """The main in this slot, if it is one."""
    return next((f for f in mains() if f.slot == slot), None)


def target(size: int) -> Folder | None:
    """The main a model of this size goes to: the first reachable one with room, else the first reachable one (its
    max size then pushes out other models)."""
    from . import archive
    reach = [f for f in mains() if f.reachable()]
    for f in reach:
        lim = f.max_bytes()
        if not lim or archive.total(f) + size <= lim:
            return f
    return reach[0] if reach else None
