"""Movies: a story in somebody's own words, made into a film scene by scene. notes/movie-builder.md says how it is
thought out; script.py is what the model gets of what is written, director.py the language model that writes, movies.py
what is kept, made and joined."""
from .movies import KIND, SceneWork, joiner
from .routes import router
from .tables import MIGRATIONS

ORDERS = {KIND: SceneWork}
WORKERS = [joiner]

__all__ = ["MIGRATIONS", "ORDERS", "WORKERS", "router"]
