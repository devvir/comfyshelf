"""The database's migrations, one per file: NNNN_name.py with up(c), which changes a database of version NNNN - 1
into one of version NNNN (PRAGMA user_version). Adding one is one new file, numbered after the last; nothing else
changes (db.migrate runs them, the launcher counts the files). A migration is never edited once released: it says
what an older database needs, whatever the code has become since. So it names tables, columns and values as they
were, and uses the app's code only where that code is the same promise (a parser, the schema's own text).

A new database is made from db.SCHEMA at the latest version and runs none of them.

An import reads another install's database, which may be newer than this code. It reads the columns both have, so a
migration that adds a table or a column, or fixes data, leaves imports working both ways. A migration that changes
what an existing column or value means, renames one or drops one, says so with CHANGES_IMPORT = True: an install
without that migration refuses to import from one that has it (export.import_version)."""
from __future__ import annotations

import importlib
import pkgutil
import re
import sqlite3
from collections.abc import Callable

_NAME = re.compile(r"(\d{4})_\w+$")


def steps() -> list[Callable[[sqlite3.Connection], None]]:
    """Every migration's up, in order. Their numbers run from 1 with none missing (a gap or a double is a mistake
    in the files, said at once)."""
    found = sorted((int(m.group(1)), name) for _f, name, _p in pkgutil.iter_modules(__path__) if (m := _NAME.match(name)))
    if [n for n, _ in found] != list(range(1, len(found) + 1)):
        raise RuntimeError(f"app/migrations: the files must be numbered 0001, 0002, ... with none missing; found {[n for n, _ in found]}")
    return [importlib.import_module(f"{__name__}.{name}").up for _n, name in found]


def import_version() -> int:
    """The number of the last migration that changes what an import reads (CHANGES_IMPORT); 0 if none does."""
    found = [(int(m.group(1)), name) for _f, name, _p in pkgutil.iter_modules(__path__) if (m := _NAME.match(name))]
    return max((n for n, name in found if getattr(importlib.import_module(f"{__name__}.{name}"), "CHANGES_IMPORT", False)), default=0)
