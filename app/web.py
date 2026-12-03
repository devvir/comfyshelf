"""The API: routes for the gallery, filters, names, jobs and ComfyUI. The page itself is the web/ app (Vite)."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import auto, context, jobs, prefs, scores
from .routes import auto as auto_routes, comfy, filters, images, jobs as job_routes, models, names, prefs as pref_routes, queue as queue_routes

@asynccontextmanager
async def lifespan(_app):
    jobs.auto_loop(context.settings)
    context.monitor.start()
    scores.start(context.settings)
    auto.start(lambda: context.comfy_client)
    yield
    scores.stop()
    context.monitor.stop()


prefs.on(("scores", "score_threads"), lambda _: (scores.stop(), scores.start(context.settings)))
app = FastAPI(title="ComfyShelf", lifespan=lifespan)
# ComfyUI's page downloads what's dragged from here onto its canvas (an image, a job's workflow)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])
for r in (images.router, filters.router, names.router, models.router, job_routes.router, comfy.router, queue_routes.router, pref_routes.router, auto_routes.router):
    app.include_router(r)
