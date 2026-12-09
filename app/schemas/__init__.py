"""What each route answers: the API's contract. The frontend's types are generated from it (web: npm run api),
so the page and the server can't drift apart unnoticed.

With COMFYSHELF_STRICT_API=1 (the tests, and the generated types) a key a route sends without declaring it
is an error; otherwise it passes through, so a slip never breaks the running app.

One module per area, found by file name: a new area is a new file here. Every name is also here, so
`schemas.Name` finds any of them."""
import importlib
import pkgutil

for _m in pkgutil.iter_modules(__path__):
    globals().update({k: v for k, v in vars(importlib.import_module(f"{__name__}.{_m.name}")).items() if not k.startswith("_")})
