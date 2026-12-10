"""What each route answers: the API's contract. The frontend's types are generated from it (web: npm run api),
so the page and the server can't drift apart unnoticed.

With COMFYSHELF_STRICT_API=1 (the tests, and the generated types) a key a route sends without declaring it
is an error; otherwise it passes through, so a slip never breaks the running app.

One module per area, found by file name: a new area is a new file here. Every name is also here, so
`schemas.Name` finds any of them."""
import importlib
import pkgutil

for _m in pkgutil.iter_modules(__path__):
    for _k, _v in vars(importlib.import_module(f"{__name__}.{_m.name}")).items():
        if _k.startswith("_"):
            continue
        if _k in globals() and globals()[_k] is not _v and isinstance(_v, type):
            raise NameError(f"app/schemas/{_m.name}.py defines {_k}, which another file here already does: every name is one answer")
        globals()[_k] = _v
