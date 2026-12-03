"""The web app: routes for the gallery, filters, names, jobs and ComfyUI, plus the page itself."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from . import context, jobs, prefs, scores
from .routes import comfy, filters, images, jobs as job_routes, models, names, prefs as pref_routes, queue as queue_routes

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app):
    jobs.auto_loop(context.settings)
    context.monitor.start()
    scores.start(context.settings)
    yield
    scores.stop()
    context.monitor.stop()


prefs.on(("scores", "score_threads"), lambda _: (scores.stop(), scores.start(context.settings)))
app = FastAPI(title="ComfyShelf", lifespan=lifespan)
# ComfyUI's page downloads what's dragged from here onto its canvas (an image, a job's workflow)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])
for r in (images.router, filters.router, names.router, models.router, job_routes.router, comfy.router, queue_routes.router, pref_routes.router):
    app.include_router(r)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def revalidate_static(request, call_next):
    """Code changes after a git pull must reach the browser: make it revalidate the page's modules."""
    resp = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)
