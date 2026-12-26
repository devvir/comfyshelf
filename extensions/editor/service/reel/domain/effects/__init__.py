"""The kinds of effect a clip can carry, and how their settings are checked.

A kind is described here (its settings, their ranges and defaults); a renderer makes it happen. Adding a kind is one new
file in this package that defines `KIND`: it is found by file name, and nothing else changes here. A renderer that
cannot make a kind does not offer it (`ports.Renderer.effects`).
"""
import re
from dataclasses import dataclass, field
from importlib import import_module
from pkgutil import iter_modules
from typing import Callable, Literal

from ..errors import EditError

ParamType = Literal["number", "bool", "choice", "media", "text", "color"]
TEXT_LIMIT = 2000   # characters in a text setting
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
Value = float | bool | str


@dataclass(frozen=True)
class Param:
    name: str
    type: ParamType
    label: str
    tip: str
    default: Value
    min: float | None = None
    max: float | None = None
    step: float | None = None
    choices: tuple[str, ...] = ()
    accepts: str = ""   # for a media setting: the kind of file it takes ("look": a .cube colour look), for the host's picker
    when: str = ""      # a switch (a bool setting) this setting only matters with on; a form shows it only then

    def check(self, value: object) -> Value:
        """The value as this setting takes it, or an EditError saying what is wrong with it."""
        if self.type == "bool":
            if not isinstance(value, bool):
                raise EditError(f"{self.label} must be on or off.")
            return value
        if self.type == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise EditError(f"{self.label} must be a number.")
            v = float(value)
            if (self.min is not None and v < self.min) or (self.max is not None and v > self.max):
                raise EditError(f"{self.label} must be between {self.min:g} and {self.max:g}.")
            return v
        if self.type == "text":
            if not isinstance(value, str):
                raise EditError(f"{self.label} must be text.")
            if len(value) > TEXT_LIMIT:
                raise EditError(f"{self.label} can be at most {TEXT_LIMIT} characters long.")
            return value
        if self.type == "color":
            if not isinstance(value, str) or not COLOR.fullmatch(value):
                raise EditError(f"{self.label} must be a colour written as #rrggbb.")
            return value.lower()
        if not isinstance(value, str) or not value:
            raise EditError(f"{self.label} must be chosen.")
        if self.type == "choice" and value not in self.choices:
            raise EditError(f"{self.label} must be one of: {', '.join(self.choices)}.")
        return value


@dataclass(frozen=True)
class EffectKind:
    name: str
    label: str
    tip: str
    applies_to: Literal["video", "audio", "any"]  # any: a clip with either
    params: tuple[Param, ...] = field(default=())
    # How the settings divide when the clip is split `at` a share of its length (0 to 1): (left part's, right part's).
    # Most effects go whole to both.
    split: "Callable[[dict[str, Value], float], tuple[dict[str, Value], dict[str, Value]]] | None" = None

    # How two parts' settings combine when the parts are joined again, the left part being `at` of the whole; None if
    # they cannot. Most need them equal.
    join: "Callable[[dict[str, Value], dict[str, Value], float], dict[str, Value] | None] | None" = None

    def __post_init__(self):
        names = {p.name: p for p in self.params}
        for p in self.params:
            assert not p.when or (p.when in names and names[p.when].type == "bool"), f"{self.name}.{p.name}: when={p.when!r} is no switch"

    def halves(self, params: dict[str, Value], at: float) -> tuple[dict[str, Value], dict[str, Value]]:
        return self.split(params, at) if self.split else (dict(params), dict(params))

    def joined(self, left: dict[str, Value], right: dict[str, Value], at: float) -> dict[str, Value] | None:
        if self.join:
            return self.join(left, right, at)
        return dict(left) if left == right else None

    def settle(self, given: dict[str, object]) -> dict[str, Value]:
        """Every setting of this kind: the given ones checked, the rest at their defaults."""
        known = {p.name: p for p in self.params}
        unknown = set(given) - set(known)
        if unknown:
            raise EditError(f"{self.label} has no setting called {', '.join(sorted(unknown))}.")
        return {p.name: p.check(given[p.name]) if p.name in given else p.default for p in self.params}


def _found() -> dict[str, EffectKind]:
    kinds: dict[str, EffectKind] = {}
    for m in iter_modules(__path__):
        kind = getattr(import_module(f"{__name__}.{m.name}"), "KIND", None)
        if isinstance(kind, EffectKind):
            kinds[kind.name] = kind
    return kinds


KINDS: dict[str, EffectKind] = _found()


def kind(name: str) -> EffectKind:
    try:
        return KINDS[name]
    except KeyError:
        raise EditError(f"There is no effect called {name}.") from None
