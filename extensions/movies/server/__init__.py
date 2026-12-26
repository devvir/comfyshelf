"""Movies: a story in somebody's own words, made into a film scene by scene. notes/movie-builder.md says how it is
thought out. A movie is kept, made and joined by movies.py. What people say of one is chosen from kinds/ and styles/
(files.py) and camera.py; its script is script.py's; each video model is a file of makers/; the language model that
writes it is writer.py's (what is asked and taken in) and director.py's (the words of it)."""
from .movies import KIND, SceneWork, holds, joiner
from .routes import router
from .tables import MIGRATIONS
from .words import TEXTS
from .writer import catcher

ORDERS = {KIND: SceneWork}
HOLDS = [holds]
WORKERS = [joiner, catcher]

__all__ = ["HOLDS", "MIGRATIONS", "ORDERS", "TEXTS", "WORKERS", "router"]
