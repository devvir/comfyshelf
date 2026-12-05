"""The API: routes for the gallery, filters, names, jobs and ComfyUI. The page itself is the web/ app (Vite)."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import auto, context, db, jobqueue, jobs, prefs, scores, thumbs, workers
from . import routes

workers.register(context.monitor, jobs.periodic(context.settings), scores.worker(context.settings),
                 auto.worker(lambda: context.comfy_client),
                 workers.Loop("queue", 0.5, lambda: jobqueue.tick(db.connect(), context.comfy_client)),  # the engine fed the next job
                 thumbs.worker(context.settings))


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
    """With a password set, nothing but signing in without a session (app/access.py)."""
    from fastapi.responses import JSONResponse
    from . import access
    if not access.allowed(request.url.path, request.cookies.get(access.COOKIE)):
        return JSONResponse({"detail": "sign in"}, status_code=401)
    return await call_next(request)
for r in routes.all_routers():   # every module of app/routes with a router: a new one is one new file
    app.include_router(r)
