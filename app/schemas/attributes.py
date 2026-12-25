"""The API's answers: image attributes (app/attributes)."""
from __future__ import annotations

from typing import Any, Literal

from .new_task import GenLora
from ._base import Out


class AttributeShow(Out):
    order: int  # its place in every list
    sidebar: int | None  # that place when it is a gallery filter, else none
    menu: int | None  # the same for an entry of its own in the image menu
    panel: bool
    card: bool
    create: bool
    axis: bool
    sort: int | None = None        # its place in the gallery's Sort list (None: not sorted by)
    sort_group: str | None = None  # the heading it stands under there


class AttributeParam(Out):
    name: str
    default: Any
    narrows: bool
    mode: bool = False  # the filter's any/all switch: images with any of the picked values, or all of them


class Attribute(Out):
    id: str
    key: str                 # its key in a filter's address
    label: str
    type: str
    origin: Literal["generation", "system", "user"]
    module: str
    many: bool
    on_prompt: bool
    fixed: bool = False      # placed by the app itself, not arranged by people
    role: str | None
    required: bool = False   # cannot be switched off on its own
    options: dict[str, Any]
    param: str
    show: AttributeShow
    kinds: list[str] = []    # the kinds of file it is about ("images", "videos"); none: every kind
    filter: bool             # it narrows the gallery
    picks: bool              # its filter's picked values are a list under key in the address
    values: bool             # its values are listed (/api/facets), with their counts
    settable: bool           # people can give it (PUT /api/attributes/{id}/values)
    valued: bool = False     # a card carries its value (so it can be a Matrix axis, a group, a stack's layers), whoever gives it
    sorts: bool = False  # the gallery can be sorted by it
    spans: bool = False  # a number whose filter takes any value or range typed in its search ("2-8", "7.5")
    custom: bool = False     # root defined it (Settings), not a module
    params: list[AttributeParam]  # the other values its filter reads from the address


class AttributeType(Out):
    id: str
    label: str
    value: Literal["text", "number", "date", "flag"]
    ranged: bool
    needs: list[str]


class ModuleAttribute(Out):
    id: str
    label: str
    enabled: bool            # root may switch a single attribute off for everyone
    required: bool           # cannot be switched off on its own


class AttributeModule(Out):
    id: str
    label: str
    builtin: bool
    required: bool           # cannot be switched off
    enabled: bool
    attributes: list[ModuleAttribute]
    installed: bool = False  # root installed it (a .zip): it can be removed
    version: str = ""
    page: str | None = None  # its page code (types' and attributes' look), loaded by the page


class Attributes(Out):
    attributes: list[Attribute]
    types: list[AttributeType]
    definable: list[str]     # the types root may define attributes of
    modules: list[AttributeModule]


class Defined(Out):
    id: str


class NotifyEvent(Out):
    id: str
    label: str
    on: bool


class NotifyDevice(Out):
    id: int
    name: str
    endpoint: str            # its address at its push service: the page tells which one is this device
    at: float | None
    last_ok: float | None    # the last notification delivered


class NotifyState(Out):
    key: str                 # the install's public key (PushManager.subscribe's applicationServerKey)
    allowed: bool            # root allows notifications through push services
    events: list[NotifyEvent]
    devices: list[NotifyDevice]


class NotifyTest(Out):
    devices: int


class Tailscale(Out):
    state: Literal["off", "starting", "login", "no-https", "running", "unavailable"]
    login: str | None = None     # the link that signs this machine in to Tailscale
    address: str | None = None   # the page's https address on the tailnet


class GenCommon(Out):
    """A batch's images: each field's value when they all have the same, None where they differ."""
    images: int
    model: str | None
    seed: int | None
    size: list[int] | None
    prompt: dict[str, str | None]       # positive, g, l, negative
    settings: dict[str, Any]            # by key: the value, or None
    loras: list[GenLora] | None  # the list when every image has the same one
    attributes: dict[str, Any] = {}     # by id: what all take from their own (None: it varies); left out when none has one


class SharedAttrs(Out):
    n: int                              # how many jobs or prompts
    attrs: dict[str, dict[str, Any]]    # by attribute: {value (what all have), mixed (they differ)}
