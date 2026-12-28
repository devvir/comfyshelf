"""What root lets each user do. A limit is one switch per user: adding one is one line here, and the Users page, the
route that changes it and what the user's own pages are told all follow.

Root is never limited, and neither is a machine nobody signs in to. The guest has what each limit says for it. A user
has what root set, else the limit's default: what a user had before the limit existed."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Limit:
    id: str
    label: str            # the column's heading on the Users page
    tip: str              # what the user may do with it on, as a sentence
    default: bool         # a user root has said nothing about
    guest: bool = False   # whether the guest may


ALL: dict[str, Limit] = {x.id: x for x in (
    Limit("download", "Downloads", "The user may download models. Models take the machine's disk, which every user shares.", False),
    Limit("adult", "Adult content", "The user sees adult models and pictures where the machine allows them, and language models write what is asked. "
                                   "Off: nothing marked adult is shown, no switch offers it, and language models are told to write nothing sexual.", True),
    Limit("cloud", "Cloud models", "The user may choose a cloud language model, where the machine offers one. What the user writes is then sent to that service under your key.", False),
)}


def of(c: sqlite3.Connection, user: dict) -> dict[str, bool]:
    """Every limit for this user: {id: may}."""
    if user["role"] == "root":
        return dict.fromkeys(ALL, True)
    if user["role"] != "user":
        return {x.id: x.guest for x in ALL.values()}
    said = {r[0]: bool(r[1]) for r in c.execute("SELECT what, may FROM user_limits WHERE user = ?", (user["id"],))}
    return {x.id: said.get(x.id, x.default) for x in ALL.values()}


def allows(what: str) -> bool:
    """May whoever asks do this? (The request's user: users.who.)"""
    from . import db, users
    w = users.who.get()
    return w is None or of(db.connect(), w.user)[what]


def put(c: sqlite3.Connection, user: dict, what: str, may: bool) -> None:
    """Root's word for one user. ValueError, as a sentence: no such limit, or not a user."""
    if what not in ALL:
        raise ValueError("There is no such permission.")
    if user["role"] != "user":
        raise ValueError("Permissions are for users only. Root may do everything, and the guest has fixed limits.")
    c.execute("INSERT INTO user_limits (user, what, may) VALUES (?,?,?) ON CONFLICT(user, what) DO UPDATE SET may = excluded.may", (user["id"], what, int(may)))
    c.commit()
