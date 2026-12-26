"""Image attributes: what an image can have (its model, seed, collection, tags, stars...), each described as data,
and what the app does with each (filter by it, set it, show it), decided by its type.

- An attribute (Attribute) is a definition: an id, a name, its type, one value or many, whether it can be set on
  the prompt (every image of it has it unless the image has its own), and a role when the app gives it a job
  (folder: the attribute whose value is where a file is filed).
- A type (types/<id>.py) is code: how values are matched, listed and counted, and on the page how a filter, an
  editor and a value look (web/src/attributes/types/<id>.tsx).
- A module (modules/<id>.py) is a package of attributes, and maybe of types. The app's own filters are the modules
  that ship with it (core_*). A module, a type or an attribute is added by adding its file: nothing else changes.

Where each attribute shows (the sidebar, the image menu, the side panel, cards, New task and the canvas, compare
axes) is presentation: each definition says where by default (Show), and Settings changes it."""
from __future__ import annotations

import importlib
import pkgutil
import re
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any

ORIGINS = ("generation", "system", "user")  # read from the file (fixed) | worked out by the app | given by people


@dataclass(frozen=True)
class Show:
    """Where an attribute shows, by default. A number is a position (lower first); None: not there."""
    sidebar: int | None = None   # a filter in the gallery's sidebar
    menu: int | None = None      # a shortcut in the image menu, to set it alone (the Attributes window sets every one)
    panel: bool = False          # the side panel's details, and the Attributes window
    card: bool = False           # on the gallery's cards
    create: bool = False         # given when an image is made: New task, the canvas's output node
    axis: bool = False           # a compare axis, a group, a stack
    sort: int | None = None      # in the gallery's Sort list (an attribute that can be sorted by: Hooks.key)
    sort_group: str | None = None  # under this heading there ("Sampling"), its entries A-Z; None: in the list itself


@dataclass(frozen=True)
class Param:
    """A value besides the picked ones that an attribute's filter reads from the address (seed ranges, all or any)."""
    name: str
    default: Any = ""
    kind: type = str
    check: Callable | None = field(default=None, compare=False)  # check(value): raises an HTTPException (400) when it is wrong
    narrows: bool = False        # a value given narrows the gallery by itself (seed ranges, days), not only how it is read (all or any)
    mode: bool = False           # the filter's switch between images with any of the picked values ("any") and all of them ("all")


@dataclass(frozen=True)
class Hooks:
    """What the server does with an attribute: its code, from its type (types/) or its module. Each is optional.

    where(attr, f) -> (sql, args) | None      the images it keeps, for what is picked (f: filtering.Filter)
    facet(attr, c, picked, f) -> {items, total}  the sidebar's few values (most recent) and the picked ones
    values(attr, c, q, unnamed, extra) -> items  every value, searched ("show all")
    sort(items) -> items                       values as read (A-Z, numbers by value...)
    axis(attr) -> sql                          its value over images, for compare axes and groups
    key(attr, f, desc) -> sql                  its value over an image, to sort the gallery by (desc: the direction,
                                               so an image with several values gives the one at that edge)
    counts, tables, watch                      what counts.py keeps for it (Count entries, the other tables they
                                               read with how a row finds its images, the images columns they read)"""
    where: Callable | None = None
    facet: Callable | None = None
    values: Callable | None = None
    sort: Callable | None = None
    axis: Callable | None = None
    key: Callable | None = None     # key(attr, f, desc) -> sql: the image's value to sort by (sorting.py)
    read: Callable | None = None    # read(attr, row) -> {value, own} | None: an image's value, from its card's row
    columns: Callable | None = None  # columns(attr) -> "expr AS name, ...": what its read needs in the cards' query
                                     # (an attribute kept in attribute_values has them from storage.py)
    set: Callable | None = None     # set(attr, c, to, value, inherit): to = {prompts, images, jobs}; inherit: back to the prompt's
    params: tuple[Param, ...] = ()
    stored: bool = False         # kept in attribute_values (storage.py): the cards' query reads it there
    clean: Callable | None = None   # clean(value) -> the values to keep (a ValueError says why one cannot be)
    compute: Callable | None = None  # compute(attr, image) -> a value | None: worked out when a new image arrives (image: its
                                     # row's values and "meta", what its file says), for an image that has none yet
    picks: bool = True           # its filter's values are picked: a list in the address, under its key (else only params)
    spans: bool = False          # a number whose filter takes any value or range typed in its search ("2-8", "7.5")
    counts: tuple = ()
    tables: dict = field(default_factory=dict)
    watch: tuple[str, ...] = ()


@dataclass(frozen=True)
class Attribute:
    id: str
    label: str
    type: str                    # a type's id (types/)
    origin: str                  # one of ORIGINS
    module: str = ""             # the module that defines it (set when the module is loaded)
    many: bool = False           # an image can have several values (tags), else one (collection)
    on_prompt: bool = False      # set on the prompt; an image has its prompt's unless it has its own
    role: str | None = None      # a job in the app: "folder" (where files are filed)
    fixed: bool = False          # the app places it itself (last among the filters, and only while it has values): not one people arrange
    required: bool = False       # cannot be switched off on its own (the app needs it); its module's switch still counts
    options: dict = field(default_factory=dict)  # what its type needs: min, max, choices, open...
    param: str = ""              # its key in a filter's address (/api/images?<param>=...); the id when empty
    show: Show = Show()
    kinds: tuple[str, ...] = ()  # the kinds of file it is about (images.kind: "images", "videos"); none: every kind. Its
                                 # filter is left out while the gallery lists another kind (filtering.py), and shown off
    hooks: Hooks = field(default=Hooks(), compare=False, repr=False)  # its server code: the type's, or the module's own

    @property
    def key(self) -> str:
        return self.param or self.id

    def to_json(self) -> dict:
        d = asdict(self)
        d.pop("hooks")
        return {**d, "key": self.key, "filter": self.hooks.where is not None, "picks": self.hooks.picks, "values": self.hooks.facet is not None,
                "settable": self.hooks.set is not None, "valued": self.hooks.read is not None, "sorts": self.hooks.key is not None and self.show.sort is not None, "spans": self.hooks.spans,
                "params": [{"name": p.name, "default": p.default, "narrows": p.narrows, "mode": p.mode} for p in self.hooks.params]}


@dataclass(frozen=True)
class Type:
    id: str
    label: str
    value: str                   # what a value is: text | number | date | flag
    ranged: bool = False         # its filter takes ranges (from, to), besides values
    needs: tuple[str, ...] = ()  # options an attribute of this type must have
    sort: Callable | None = field(default=None, compare=False, repr=False)  # values as read, for attributes without their own
    # for attributes people give (storage.py): how a given value is cleaned, and how a filter matches values
    clean: Callable | None = field(default=None, compare=False, repr=False)  # clean(attr, value) -> one value; ValueError: says why not
    match: str = "exact"         # exact (case aside) | number | prefix (a folder: what is below it too)
    definable: bool = False      # root may define attributes of it (Settings)
    settings: tuple[str, ...] = ()  # the options root sets for one: choices, min, max


@dataclass(frozen=True)
class Module:
    id: str
    label: str
    attributes: tuple[Attribute, ...] = ()
    builtin: bool = False        # ships with the app
    required: bool = False       # cannot be switched off (the app needs it)


def _load(package: str, name: str) -> list:
    pkg = importlib.import_module(package)
    mods = [importlib.import_module(f"{package}.{m.name}") for m in pkgutil.iter_modules(pkg.__path__) if not m.name.startswith("_")]
    return [getattr(m, name) for m in mods if hasattr(m, name)]


_off: set[str] = set()   # modules switched off (Settings)
_every: list[Module] = []  # every module, those switched off too
_attrs_off: set[str] = set()  # single attributes switched off (Settings)
_types: dict[str, Type] | None = None
_modules: list[Module] | None = None
_attrs: dict[str, Attribute] | None = None


def applies(a: "Attribute", kind: str) -> bool:
    """Whether an attribute is about the kind of file the gallery lists ("all": every kind, so every attribute)."""
    return not a.kinds or kind == "all" or kind in a.kinds


class DefinitionError(ValueError):
    pass


ID = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
# words the gallery's address uses besides attributes' keys: an attribute named like one would be read as it
RESERVED = {"limit", "offset", "sort", "q", "focus", "missing", "axis", "unnamed", "request", "front", "after", "ids", "id", "key", "values", "show"}


def reserved() -> set[str]:
    """Every word an attribute's id or key may not be: the address's own, and every attribute's extra values."""
    return RESERVED | {p.name for a in (_attrs or {}).values() for p in a.hooks.params}


def clean_value(a: "Attribute", value) -> list:
    """The values to keep for what was given to an attribute (its type's cleaning, each once, case aside); a
    ValueError says, in a sentence, why a value cannot be."""
    t = all_types().get(a.type)
    items = value if isinstance(value, list) else [] if value in (None, "") else [value]
    out, seen = [], set()
    for x in items:
        x = t.clean(a, x) if t and t.clean else (str(x).strip() or None)
        if x is None or str(x).lower() in seen:
            continue
        seen.add(str(x).lower())
        out.append(x)
    return out if a.many else out[:1]


def _check(a: Attribute, types: dict[str, Type]) -> None:
    t = types.get(a.type)
    if not t:
        raise DefinitionError(f"{a.module}.{a.id}: no type {a.type!r}")
    if a.origin not in ORIGINS:
        raise DefinitionError(f"{a.module}.{a.id}: origin {a.origin!r} is not one of {', '.join(ORIGINS)}")
    missing = [o for o in t.needs if o not in a.options]
    if missing:
        raise DefinitionError(f"{a.module}.{a.id}: a {t.id} needs {', '.join(missing)}")
    if t.id in ("number", "rating") and "min" in a.options and "max" in a.options and a.options["min"] > a.options["max"]:
        raise DefinitionError(f"{a.module}.{a.id}: min is above max")


def _switches() -> tuple[set[str], set[str]]:
    """The modules switched off and the single attributes switched off, once the database is open."""
    from .. import db
    if db._path is None:
        return set(), set()
    from . import defined
    c = db.connect()
    return defined.disabled(c), defined.switched_off(c)


def _defined() -> list[Module]:
    """The attributes root defined (one more module), once the database is open. Each is checked against its type,
    so every type (the app's and installed modules') must be known first."""
    from .. import db
    if db._path is None:
        return []
    from . import defined
    return [defined.module(db.connect())]


_installed: dict[str, dict] = {}  # installed modules' manifests (installed.py), by id


def _from_folder(off: set[str], types: dict[str, Type]) -> list[Module]:
    """The modules root installed (the data folder's modules/), once the database is open; those switched off
    without running their code. The types they bring are added to these."""
    global _installed
    from .. import db
    if db._path is None:
        return []
    from . import installed
    mods, _installed = installed.load(off, types)
    return mods


def installed_modules() -> dict[str, dict]:
    if _attrs is None:
        load()
    return dict(_installed)


_while = threading.local()  # .types: the types known so far, for the code run while this thread reads the registry


def _load_all() -> None:
    """Every type and module there is (those switched off left out), each attribute checked against its type."""
    outer = getattr(_while, "types", None)  # (opening the database can read the attributes in the middle of this)
    _while.types = {t.id: t for t in _load(f"{__name__}.types", "TYPE")}
    try:
        _read(_while.types)
    finally:
        _while.types = outer


def _read(types: dict[str, Type]) -> None:
    global _types, _modules, _attrs, _off, _every, _attrs_off
    off, attrs_off = _switches()
    theirs = _from_folder(off, types)
    extra = _defined()
    modules = sorted([*_load(f"{__name__}.modules", "MODULE"), *extra, *theirs], key=lambda m: (not m.builtin, m.id))
    _off = {m.id for m in modules if m.id in off and not m.required}
    every_ = modules
    modules = [m for m in modules if m.id not in _off]
    attrs: dict[str, Attribute] = {}
    for m in modules:
        for a in m.attributes:
            if a.id in attrs_off and not a.required:
                continue
            a = Attribute(**{**a.__dict__, "module": m.id})
            t = types.get(a.type)
            if t and t.sort and not a.hooks.sort:  # the type's way of ordering values, unless the attribute has its own
                a = Attribute(**{**a.__dict__, "hooks": Hooks(**{**a.hooks.__dict__, "sort": t.sort})})
            try:
                if not ID.match(a.id) or not ID.match(a.key):
                    raise DefinitionError(f"{m.id}.{a.id}: an id is lowercase letters, digits and _")
                if not m.builtin and (a.id in RESERVED or a.key in RESERVED):
                    raise DefinitionError(f"{m.id}.{a.id}: the address uses that word")
                if a.id in attrs or a.key in {x.key for x in attrs.values()}:
                    raise DefinitionError(f"{m.id}.{a.id}: {attrs.get(a.id, a).module} defines it already")
                _check(a, types)
            except DefinitionError:
                if m.builtin:
                    raise
                import logging  # another module's mistake leaves that attribute out, not the app
                logging.getLogger("comfyshelf.attributes").exception("attribute left out")
                continue
            attrs[a.id] = a
    if sum(a.role == "folder" for a in attrs.values()) > 1:
        raise DefinitionError("only one attribute may decide the folder")
    _types, _modules, _attrs, _every = types, modules, attrs, every_
    _attrs_off = {a.id for m in every_ for a in m.attributes if a.id in attrs_off and not a.required}


_reloading = threading.RLock()  # re-entered when opening the app reads the attributes again


def load() -> None:
    """The registry read, one reader at a time."""
    with _reloading:
        _load_all()


def reload() -> None:
    """Again, after a module or a definition changed (Settings), or once the database is open. Whoever reads
    meanwhile gets the registry as it was, whole, until the new one is whole: it is never emptied first."""
    load()


def every_module() -> list[Module]:
    """Every module, those switched off too (Settings lists them)."""
    if _attrs is None:
        load()
    return list(_every)


def switched_off() -> set[str]:
    """Modules switched off."""
    if _attrs is None:
        load()
    return set(_off)


def attributes_off() -> set[str]:
    """Single attributes switched off (their modules on or off)."""
    if _attrs is None:
        load()
    return set(_attrs_off)


def all_types() -> dict[str, Type]:
    now = getattr(_while, "types", None)  # asked by what is being read: an installed module's code, a definition of root's
    if now is not None:
        return now
    if _types is None:
        load()
    return _types  # type: ignore[return-value]


def all_modules() -> list[Module]:
    if _modules is None:
        load()
    return _modules  # type: ignore[return-value]


def all() -> list[Attribute]:  # noqa: A001 - the registry's own word
    if _attrs is None:
        load()
    return list(_attrs.values())  # type: ignore[union-attr]


def get(id: str) -> Attribute | None:  # noqa: A002
    if _attrs is None:
        load()
    return _attrs.get(id)  # type: ignore[union-attr]


def by_key(key: str) -> Attribute | None:
    """The attribute a filter's address names (its param, else its id)."""
    return next((a for a in all() if a.key == key), None)


def in_sidebar() -> list[Attribute]:
    return sorted((a for a in all() if a.show.sidebar is not None), key=lambda a: a.show.sidebar)  # type: ignore[arg-type, return-value]
