"""The API: routes for the gallery, filters, names, jobs and ComfyUI. The page itself is the web/ app (Vite)."""
from __future__ import annotations

import inspect
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import auto, context, db, events, jobqueue, jobs, notify, prefs, scores, thumbs, workers
from . import routes

events.load()  # what reacts to what happens: app/listeners/, each a file of its own

workers.register(context.monitor, jobs.periodic(context.settings), scores.worker(context.settings),
                 auto.worker(lambda: context.comfy_client),
                 workers.Loop("queue", 0.5, lambda: jobqueue.tick(db.connect(), context.comfy_client)),  # the engine fed the next job
                 thumbs.worker(context.settings), notify.worker())


@asynccontextmanager
async def lifespan(_app):
    workers.start_all()
    yield
    workers.stop_all()


prefs.on(("gallery.scores.on", "gallery.scores.threads"), lambda _: workers.get("scores").restart())
app = FastAPI(title="ComfyShelf", lifespan=lifespan)
@app.middleware("http")
async def engine_page_reads(request, call_next):
    """ComfyUI's page (this machine, another port) downloads what is dragged from here onto its canvas: an image, a
    job's workflow. Only that page may read across: no other site gets Access-Control-Allow-Origin."""
    from urllib.parse import urlsplit
    r = await call_next(request)
    origin = request.headers.get("origin") or ""
    here = urlsplit("//" + (request.headers.get("x-forwarded-host") or request.headers.get("host") or "")).hostname
    if request.method == "GET" and origin and here and urlsplit(origin).hostname == here:
        r.headers["Access-Control-Allow-Origin"] = origin
        r.headers["Vary"] = "Origin"
    return r


@app.middleware("http")
async def careful_headers(request, call_next):
    """What the browser is told about every answer: a file is what its type says (never guessed), the page is not
    shown inside another site's page, and the address of a page here is not passed on to other sites."""
    r = await call_next(request)
    r.headers.setdefault("X-Content-Type-Options", "nosniff")
    r.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    r.headers.setdefault("Referrer-Policy", "same-origin")
    return r


@app.middleware("http")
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
    if w and not token and not access.known_host(request.headers.get("x-forwarded-host") or request.headers.get("host") or ""):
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
@app.exception_handler(PermissionError)
async def not_allowed(_request, e):
    """What a user may not do in this space (users.py): told plainly, not a crash."""
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": str(e)}, status_code=403)


for r in routes.all_routers():   # every module of app/routes with a router: a new one is one new file
    for route in r.routes:       # each route is one piece of work on the database: kept whole, or undone (db.owned)
        if hasattr(route, "endpoint") and not inspect.iscoroutinefunction(route.endpoint):
            work = db.owned(route.endpoint)
            work.__signature__ = inspect.signature(route.endpoint, eval_str=True)  # its types, read where it was written
            route.endpoint = work
    app.include_router(r)
