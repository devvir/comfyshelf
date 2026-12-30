"""The API's answers: the Manager."""
from __future__ import annotations

from pydantic import BaseModel

from ._base import Out


class EnginePack(Out):
    url: str
    commit: str
    dir: str
    notes: list[str]
    loaded: bool  # the running engine has nodes from it


class Pending(Out):
    known: bool                       # what the engine was built from is known
    comfyui: list[str | None] | None  # [built, set] when they differ
    added: list[str]
    removed: list[str]
    changed: list[str]


class CardUp(Out):
    label: str  # the card's name
    up: bool    # its engine answers
    id: str = ""  # the engine's id (gpu0...): its log, its start and stop


class MachineCard(Out):
    n: int        # its number among the machine's cards, from 1
    used: bool    # it has an engine
    label: str    # the card's name where its engine says it, else "Card N"


class Running(Out):
    up: bool
    version: str | None
    dirs: list[str]
    cards: list[CardUp] = []  # a machine with several cards: each card's engine (the rest of this is the first's: they are one build)


class EngineState(Out):
    comfyui: str | None
    packs: list[EnginePack]
    pending: Pending
    running: Running
    local: list[str] = []  # your own packs: folders in custom_nodes/ (built in at the next build)


class CatalogPack(Out):
    url: str
    title: str
    author: str
    description: str
    added: bool


class PackRef(Out):
    url: str
    title: str
    stars: int = 0


class BuildState(Out):
    running: bool
    ok: bool | None
    started: float | None
    finished: float | None
    step: str | None
    task: str | None = None
    log: list[str]


class ProfileOut(Out):
    id: int
    name: str
    own: bool                # a user's own space (the signed-in user's, or, for root, someone's)
    owner: str | None        # whose, when a user's own
    users: list[str] = []    # who may use it, when shared (root sees this)
    adds: bool = False       # this user may put things in it (their own, a shared one): somewhere a creation can be moved to


class UserOut(Out):
    id: int
    name: str
    role: str                # root | user | guest
    disabled: bool
    must_set: bool           # still on the password root gave them
    can_download: bool = False  # may download models (root always, the guest never)
    limits: dict[str, bool] = {}  # what root lets this user do (app/limits.py), by the limit's id
    profiles: list[str]      # the shared spaces given to them


class Access(Out):
    protected: bool          # root has a password: the page asks who you are
    signed_in: bool          # this browser may use the page
    asked: bool              # the first visit asked whether to set one
    level: str               # local | lan | everywhere
    guest: bool              # the guest may sign in (on, and the page open to everywhere)
    user: UserOut | None     # who is signed in
    profile: ProfileOut | None  # the space they are in
    profiles: list[ProfileOut]  # the spaces they may switch to (one: no switching shown)
    can_add: bool            # may put images in this space (not root in another user's own)
    install: str             # this install's id: another one finding it on the network knows it is not itself
    now: float                   # the server's clock as it answered: what happens from then on, the page's stream says (GET /api/events since)


class Reach(Out):
    level: str               # local | lan | everywhere
    address: str | None      # how other devices reach the page, when they may (this machine's name)
    applying: bool           # the page's address is being changed
    public: str | None = None  # the page's address from outside, when a tunnel to it runs on this machine (ngrok)
    port: str = "8865"       # the page's port (for a tunnel or a router to point at)


class NewUser(Out):
    user: UserOut
    password: str            # the one-time password root gives them; shown once


class QueueCheck(Out):
    comfyui: int          # jobs waiting in that ComfyUI's own queue
    manager: bool         # it has the Queue Manager extension
    manager_pending: int  # jobs the Queue Manager holds
    running: bool


class QueueImport(Out):
    running: bool
    done: int
    total: int
    added: int
    skipped: int
    failed: int          # refused by the engine
    lacking: int         # need node types the engine lacks (not sent)
    reasons: dict[str, int]  # why the engine refused jobs: how many each
    missing: dict[str, int]  # node types the engine lacks: how many jobs need each (those weren't sent)
    error: str | None
    waiting: bool = False      # the engine is starting: waited for
    url: str | None = None     # where the jobs come from (the page continues after a reload)
    source: str | None = None  # comfyui or manager


class ImportOffer(Out):
    offer: bool          # ask whether to bring one in
    folders: list[str]   # the installs found (a running one first)


class ImportCheck(Out):
    comfyui: bool
    models: str  # link (the same disk: no space used twice), copy (another disk), none
    models_size: str | None = None
    models_files: int | None = None
    images: str
    images_size: str | None = None
    images_files: int | None = None
    free: str | None = None
    workflows: int = 0
    packs: int = 0
    done: bool = False  # this install was brought in already


class ImportIn(BaseModel):
    folder: str


class CatalogModel(Out):
    name: str
    type: str
    base: str
    filename: str
    url: str
    size: str
    description: str
    folder: str
    source: str = ""
    page: str = ""
    downloads: int = 0


class ModelSearch(Out):
    found: list[CatalogModel]
    failed: dict[str, str]  # a source that couldn't answer: why
    labels: dict[str, str]  # each source's name


class ModelDownload(Out):
    id: str
    url: str
    folder: str
    filename: str
    total: int
    done: int
    state: str
    error: str | None
    started: float
    key: str | None = None    # refused for want of an account key: its setting (comfy.tokens.<key>)
    site: str | None = None   # the site that asked for it
    key_page: str | None = None  # where an account on that site makes its key
    slot: int = 1             # the main model folder it goes to: 1 the built-in folder, 2 or 3


class EngineLog(Out):
    text: str


class PartialDownload(Out):
    """A download that stopped and was never finished: its .part file in the models folder."""
    folder: str
    name: str
    size: int


class DownloadsChanged(Out):
    n: int  # how many downloads were paused or resumed


class PartialsGone(Out):
    n: int


class ShelfUpdate(Out):
    at: str | None = None        # the version here (its commit, short)
    date: str | None = None      # ... and its day
    behind: int = 0              # how many changes are newer
    changes: list[str] = []      # what each is, the newest first (50 at most)
    error: str | None = None     # why ComfyShelf's updates could not be looked for


class ComfyUpdate(Out):
    now: str | None = None       # the release set
    latest: str | None = None
    newer: bool = False          # the latest is another than the one set
    error: str | None = None


class PackUpdate(Out):
    url: str
    dir: str
    now: str                     # the commit set
    latest: str | None = None    # its newest commit, when it is another
    error: str | None = None


class Updates(Out):
    shelf: ShelfUpdate
    comfyui: ComfyUpdate
    packs: list[PackUpdate]      # every pack of the engine
    checked: float               # when they were looked for
