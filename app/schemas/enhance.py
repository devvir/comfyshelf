"""The API's answers: Enhance."""
from __future__ import annotations

from typing import Literal

from ._base import Out
from .tasks import ComfyConn


class Missing(Out):
    name: str
    url: str
    where: str
    optional: str | None = None
    setting: str | None = None  # the template's setting that names it: another choice there needs it no more


class EnhanceStep(Out):
    step: Literal["face", "hands", "people", "textures", "upscale"]
    label: str
    denoise: float | None = None  # none: a step without sampling (upscale)
    add: str | None = None
    scale: float | None = None
    upscaler: str | None = None   # '': the best installed, '-': a plain resize
    scales: list[float] | None = None
    detectors: list[str] | None = None
    upscalers: list[str] | None = None


class PrefLora(Out):
    name: str
    strength: float


class EnhanceSampling(Out):  # each one set, or none: each image's own
    sampler_name: str | None
    scheduler: str | None
    steps: int | None
    cfg: float | None


class EnhanceInfo(Out):
    kind: Literal["face", "hands", "people", "textures", "upscale", "all"]
    label: str
    upscale: EnhanceStep | None   # upscaling offered on top (none: the enhancement is the upscaling)
    samplers: list[str]
    schedulers: list[str]
    image_id: int
    thumb: str
    size: list[int]  # width, height
    seed: int | None
    steps: list[EnhanceStep]
    missing: list[Missing]
    problem: str | None
    comfy: ComfyConn
    model: str
    models: list[str]
    loras: list[PrefLora]
    sampling: EnhanceSampling


class EnhanceItem(Out):
    id: int
    status: str
    prompt_id: str | None
    reason: str | None


class EnhanceResult(Out):
    sent: int
    exists: int
    queued: int
    failed: int
    reasons: list[str]
    error: str | None
    not_sent: int
    items: list[EnhanceItem]


class AutoFailed(Out):
    stars: int
    aesthetic: int
    match: int


class AutoPreview(Out):
    of: int
    passed: int
    failed: AutoFailed
    unscored: int


class AutoSent(Out):
    sent: int
