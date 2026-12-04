"""The API: routes for the gallery, filters, names, jobs and ComfyUI. The page itself is the web/ app (Vite)."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import auto, context, jobs, prefs, scores, workers
from .routes import auto as auto_routes, canvas as canvas_routes, manager as manager_routes, comfy, filters, images, jobs as job_routes, models, names, prefs as pref_routes, queue as queue_routes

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
for r in (canvas_routes.router, manager_routes.router, images.router, filters.router, names.router, models.router, job_routes.router, comfy.router, queue_routes.router, pref_routes.router, auto_routes.router):
    app.include_router(r)
