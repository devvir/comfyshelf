"""The API: routes for the gallery, filters, names, jobs and ComfyUI. The page itself is the web/ app (Vite)."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
# ComfyUI's page downloads what's dragged from here onto its canvas (an image, a job's workflow)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])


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
    w = access.resolve(request.cookies.get(access.COOKIE))
    if not w and not access.open_path(request.url.path):
        return JSONResponse({"detail": "sign in"}, status_code=401)
    if w and not w.root and request.url.path.startswith("/api/manager") and (request.method != "GET" or request.url.path.endswith("/engine-log")):
        return JSONResponse({"detail": "The engine and its tools are root's."}, status_code=403)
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
    app.include_router(r)
