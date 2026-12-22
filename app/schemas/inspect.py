"""The API's answers: Inspect."""
from __future__ import annotations

from typing import Literal

from ._base import Out


class InspectHardware(Out):
    kind: str | None      # cuda, xpu, cpu...; none: the engine did not answer
    name: str
    gb: float


class InspectDownload(Out):
    done: int
    total: int
    state: Literal["downloading", "failed", "done"]
    error: str | None


class InspectModel(Out):
    id: str
    label: str
    size: int
    page: str
    licence: str
    installed: bool
    download: InspectDownload | None
    ok: bool
    slow: bool
    why: str


class InspectChoice(Out):
    value: str
    label: str


class InspectOption(Out):
    id: str
    label: str
    kind: Literal["choice", "number", "text", "toggle"]
    default: str | float | bool | None
    value: str | float | bool | None
    choices: list[InspectChoice]
    min: float | None
    max: float | None
    step: float | None
    hint: str
    tip: str = ""  # what it does, shown on its label


class InspectInstall(Out):
    state: Literal["off", "installing", "on", "failed"]
    error: str | None


class InspectChecker(Out):
    id: str
    label: str
    finds: str
    family: str
    lost: str
    unavailable: str
    ok: bool
    slow: bool
    why: str
    use: Literal["auto", "on", "off"]
    picked: bool
    model: str | None
    models: list[InspectModel]
    options: list[InspectOption]
    gates: bool
    engine_lacks: list[str]
    install: InspectInstall | None   # a checker with a container of its own: whether it is installed


class InspectEngine(Out):
    ok: bool
    error: str | None


class InspectLastChecker(Out):
    model: str | None
    options: dict


class InspectLast(Out):
    rule: Literal["any", "all"]
    checkers: dict[str, InspectLastChecker]  # the checkers ticked in that run


class InspectInfo(Out):
    hardware: InspectHardware
    slow: bool
    root: bool
    may_download: bool
    engine: InspectEngine
    rule: Literal["any", "all"]
    checkers: list[InspectChecker]
    last: InspectLast | None = None  # what this user ran last: the window starts from it


class InspectAsk(Out):
    images: int           # images some asked-for checkers looked at with other settings (or before settings were kept)
    unknown: int          # of those, the ones only looked at before settings were kept: their settings are not known
    checkers: list[str]   # those checkers' names


class InspectResult(Out):
    sent: int             # images queued
    jobs: int             # the jobs they went in (Images per Inspect job)
    exists: int
    queued: int
    checked: int          # images every asked-for checker has looked at already, with these settings: not queued
    ask: InspectAsk | None  # set: nothing was queued; run again with again true (check those again) or false
    failed: int
    not_sent: int
    reasons: list[str]
    error: str | None
