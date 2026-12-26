"""Films whose scenes are all made, joined (app/films.py)."""
from .. import films, workers

worker = workers.Loop("films", 60, films.tick)  # by itself after a restart; else a scene's video says so (listeners/films.py)
films.wake = worker.wake
