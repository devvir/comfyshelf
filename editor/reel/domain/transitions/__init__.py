"""The kinds of transition between two clips on a track. Adding one is a new file here that defines `KIND`."""
from dataclasses import dataclass
from importlib import import_module
from pkgutil import iter_modules

from ..errors import EditError


@dataclass(frozen=True)
class TransitionKind:
    name: str
    label: str
    tip: str


def _found() -> dict[str, TransitionKind]:
    kinds = (getattr(import_module(f"{__name__}.{m.name}"), "KIND", None) for m in iter_modules(__path__))
    return {k.name: k for k in kinds if isinstance(k, TransitionKind)}


KINDS: dict[str, TransitionKind] = _found()


def kind(name: str) -> TransitionKind:
    try:
        return KINDS[name]
    except KeyError:
        raise EditError(f"There is no transition called {name}.") from None
