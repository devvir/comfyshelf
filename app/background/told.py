"""Reads what each new model file is (told.py), from the first few megabytes of it: once ComfyShelf starts, when a
download arrives, and every minute for the files put in the folders by hand."""
from .. import db, told
from ..workers import Loop


def _run() -> None:
    told.sweep(db.connect())


worker = Loop("model files", 60.0, _run)
worker.wake()  # the first round at once
