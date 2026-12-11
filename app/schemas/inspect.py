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


class InspectInfo(Out):
    hardware: InspectHardware
    slow: bool
    root: bool
    may_download: bool
    engine: InspectEngine
    rule: Literal["any", "all"]
    checkers: list[InspectChecker]


class InspectResult(Out):
    sent: int
    exists: int
    queued: int
    failed: int
    not_sent: int
    reasons: list[str]
    error: str | None
