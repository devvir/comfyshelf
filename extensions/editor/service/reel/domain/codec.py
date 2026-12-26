"""Projects and edits as plain data (dicts, lists, strings and numbers), for storing and for the API.

Fractions are written as "num/den" strings so a rate like 30000/1001 survives exactly. Decoding is driven by the
types the dataclasses declare, so a new edit or field needs nothing here.
"""
import dataclasses
import types
import typing
from fractions import Fraction
from typing import Any, Mapping

from .edits import EDITS, Edit
from .errors import EditError
from .model import Project

FORMAT = 1  # the version of the stored form; raise it, and read the old one, when the form changes incompatibly


def encode(value: Any) -> Any:
    if isinstance(value, Fraction):
        return f"{value.numerator}/{value.denominator}"
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: encode(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    if isinstance(value, Mapping):
        return {str(k): encode(v) for k, v in value.items()}
    return value


def decode(tp: Any, value: Any) -> Any:
    origin, args = typing.get_origin(tp), typing.get_args(tp)
    if origin in (typing.Union, types.UnionType):
        if value is None and type(None) in args:
            return None
        for a in (a for a in args if a is not type(None)):
            try:
                return decode(a, value)
            except (TypeError, ValueError, KeyError):
                continue
        raise ValueError(f"{value!r} does not fit {tp}")
    if origin is typing.Literal:
        if value not in args:
            raise ValueError(f"{value!r} is not one of {args}")
        return value
    if tp is Fraction:
        if isinstance(value, bool):
            raise TypeError("not a number")
        if isinstance(value, str) and "/" in value:
            n, d = value.split("/", 1)
            return Fraction(int(n), int(d))
        return Fraction(str(value))
    if origin is tuple:
        return tuple(decode(args[0], v) for v in value)
    if origin in (dict, Mapping, typing.Mapping) or tp is dict:
        if not isinstance(value, Mapping):
            raise TypeError("not a mapping")
        return dict(value)
    if dataclasses.is_dataclass(tp):
        hints = typing.get_type_hints(tp)
        fields = {f.name for f in dataclasses.fields(tp)}
        unknown = set(value) - fields
        if unknown:
            raise ValueError(f"unknown fields {sorted(unknown)}")
        return tp(**{k: decode(hints[k], v) for k, v in value.items()})
    if tp is float and isinstance(value, int) and not isinstance(value, bool):
        return float(value)
    if tp in (int, float, str, bool):
        if type(value) is not tp:
            raise TypeError(f"{value!r} is not a {tp.__name__}")
        return value
    return value


def project_to_data(project: Project) -> dict:
    return {"format": FORMAT, **encode(project)}


def project_from_data(data: Mapping) -> Project:
    data = dict(data)
    if data.pop("format", FORMAT) != FORMAT:
        raise ValueError("This project was saved by a newer version of the editor.")
    return decode(Project, data).checked()


def edit_to_data(edit: Edit) -> dict:
    return {"edit": edit.name, **encode(edit)}


def edit_from_data(data: Mapping) -> Edit:
    """An edit from its plain form ({"edit": "split", "clip": "c3", "at": 120}). A malformed one is an EditError."""
    data = dict(data)
    name = data.pop("edit", None)
    cls = EDITS.get(name) if isinstance(name, str) else None
    if cls is None:
        raise EditError(f"There is no edit called {name}.")
    try:
        return decode(cls, data)
    except (TypeError, ValueError, KeyError) as e:
        raise EditError(f"The {cls.label} edit is not well formed: {e}.") from None
