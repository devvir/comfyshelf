"""The API: routes for the gallery, filters, names, jobs and ComfyUI. The page itself is the web/ app (Vite)."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import auto, context, jobs, prefs, scores, workers
from . import routes

workers.register(context.monitor, jobs.periodic(context.settings), scores.worker(context.settings),
                 auto.worker(lambda: context.comfy_client))


@asynccontextmanager
async def lifespan(_app):
    workers.start_all()
    yield
    workers.stop_all()


prefs.on(("gallery.scores.on", "gallery.scores.threads"), lambda _: workers.get("scores").restart())
app = FastAPI(title="ComfyShelf", lifespan=lifespan)
# ComfyUI's page downloads what's dragged from here onto its canvas (an image, a job's workflow)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])
for r in routes.all_routers():   # every module of app/routes with a router: a new one is one new file
    app.include_router(r)
