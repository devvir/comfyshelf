"""The API: routes for the gallery, filters, names, jobs and ComfyUI. The page itself is the web/ app (Vite)."""
from __future__ import annotations

import inspect
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import background, cancellable, db, events, extensions, routes, slow, squeeze, unexpected, workers
from .config import OutputAway


@asynccontextmanager
async def lifespan(_app):
    # threads take turns ten times as often as Python's default (5 ms): a request reading rows from the database
    # gives its turn away at every row, and behind one busy background thread waited 5 ms for each (a list of 2,000
    # rows: ten seconds). Measured: a queue page behind a busy thread, 3.6 s at the default, 0.5 s at this
    sys.setswitchinterval(0.0005)
    from . import memory
    memory.frugal()
    workers.start_all()
    yield
    workers.stop_all()


async def engine_page_reads(request, call_next):
    """ComfyUI's page (this machine, the engine's port) downloads what is dragged from here onto its canvas: an image,
    a job's workflow. Only that page may read across: no other site gets Access-Control-Allow-Origin, nor another
    page of this machine on some other port."""
    from urllib.parse import urlsplit
    r = await call_next(request)
    origin = request.headers.get("origin") or ""
    if request.method != "GET" or not origin:
        return r
    here = urlsplit("//" + (request.headers.get("x-forwarded-host") or request.headers.get("host") or "")).hostname
    try:
        from . import prefs
        engine = urlsplit(prefs.now().comfy.server.url).port
        o = urlsplit(origin)
        same = bool(here) and o.hostname == here and o.port == engine
    except Exception:  # noqa: BLE001 - an Origin that is no address, settings not loaded: not the engine's page
        same = False
    if same:
        r.headers["Access-Control-Allow-Origin"] = origin
        r.headers["Vary"] = "Origin"
    return r


async def careful_headers(request, call_next):
    """What the browser is told about every answer: a file is what its type says (never guessed), the page is not
    shown inside another site's page, and the address of a page here is not passed on to other sites."""
    r = await call_next(request)
    r.headers.setdefault("X-Content-Type-Options", "nosniff")
    r.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    r.headers.setdefault("Referrer-Policy", "same-origin")
    return r


async def signed_in(request, call_next):
    """Who the request is from (users.py), and whether it may come from there (access.py): nothing but signing
    in without a session; nothing at all from beyond the access level."""
    from fastapi.responses import JSONResponse
    from . import access, users
    if not access.reachable(access.client_ip(request.headers, request.client.host if request.client else None)):
        return JSONResponse({"detail": "ComfyShelf is not open to this network"}, status_code=403)
    if access.from_elsewhere(request.method, request.headers):
        return JSONResponse({"detail": "Another site cannot make changes here."}, status_code=403)
    token = request.cookies.get(access.COOKIE)
    w = access.resolve(token)
    # root signed in by default (no password), not by a session: so is a request whose cookie is no session at all
    default = w is not None and users.resolve(token) is None
    if default and not access.on_this_machine(access.client_ip(request.headers, request.client.host if request.client else None)):
        w = None  # root without a password is signed in by default on this machine only: another device signs in, once root has a password
    if w and default and not access.known_host(request.headers.get("x-forwarded-host") or request.headers.get("host") or ""):
        # root signed in by default (no password), asked for by another name: a site's own, maybe (DNS rebinding)
        return JSONResponse({"detail": "Open ComfyShelf at its own address, such as localhost or this machine's IP address."}, status_code=403)
    if not w and not access.open_path(request.url.path):
        return JSONResponse({"detail": "Sign in to continue."}, status_code=401)
    token, from_page = users.who.set(w), events.origin.set(request.headers.get("x-client"))
    try:
        return await call_next(request)
    finally:
        users.who.reset(token)
        events.origin.reset(from_page)


async def not_allowed(_request, e):
    """What a user may not do in this space (users.py): told plainly, not a crash."""
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": str(e)}, status_code=403)


async def output_away(_request, e):
    """The output folder's drive is away (config.py): said, and nothing changed."""
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": str(e)}, status_code=409)


def _include(app: FastAPI, r, prefix: str = "") -> None:
    for route in r.routes:  # each route is one piece of work on the database: kept whole, or undone (db.owned)
        if hasattr(route, "endpoint") and not inspect.iscoroutinefunction(route.endpoint) and not getattr(route.endpoint, "_owned", False):
            work = slow.told(cancellable.stoppable(db.owned(route.endpoint)))  # and stopped when its client goes away, if it only reads (cancellable.py)
            work.__signature__ = inspect.signature(route.endpoint, eval_str=True)  # its types, read where it was written
            work._owned = True
            route.endpoint = work
    app.include_router(r, prefix=prefix)


def _extensions_changed(app: FastAPI) -> None:
    """What the extensions running add to the server: their routes, each extension's under /api/x/<id>, after the app's
    own; and what they run behind (workers). A router that cannot be served leaves that extension's out, not the app."""
    staged = FastAPI()
    first = len(staged.router.routes)
    for e, r in extensions.of("router"):
        try:
            _include(staged, r, f"/api/x/{e.id}")
        except Exception:  # noqa: BLE001 - an extension's mistake
            extensions.log.exception("the routes of %s left out", e.id)
    theirs = staged.router.routes[first:]
    for x in theirs:
        x._extension = True  # type: ignore[attr-defined]
    app.router.routes = [*(x for x in app.router.routes if not getattr(x, "_extension", False)), *theirs]  # one assignment: a request sees the old list or the new one
    app.openapi_schema = None
    workers.of_extensions([w for _e, w in extensions.of("WORKERS")])


def create_app() -> FastAPI:
    """The server, put together: what reacts to events (app/listeners/), what runs in the background
    (app/background/), what is checked on every request, and the routes (app/routes/). Each of those is a folder
    where a new file is all it takes."""
    events.load()
    workers.register(*background.all_workers())
    app = FastAPI(title="ComfyShelf", lifespan=lifespan)
    for check in (engine_page_reads, careful_headers, signed_in):  # the last one added sees a request first
        app.middleware("http")(check)
    app.exception_handler(PermissionError)(not_allowed)
    app.exception_handler(cancellable.Gone)(cancellable.gone)
    app.exception_handler(OutputAway)(output_away)
    app.exception_handler(Exception)(unexpected.unexpected)  # what nobody foresaw: a sentence, and in dev what failed and where
    for r in routes.all_routers():
        _include(app, r)
    extensions.on_change(lambda: _extensions_changed(app))
    app.add_middleware(squeeze.Squeeze)  # large JSON answers sent small, and not sent again to a page that holds them
    app.add_middleware(cancellable.StopsWithClient)  # outside the ones above: it is the one that hears the client
    app.add_middleware(slow.Arrived)  # added last: it sees a request first
    return app


app = create_app()
