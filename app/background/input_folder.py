"""The engine's input folder swept every ten minutes (app/input_folder.py): what no job needs, once old enough."""
from .. import db, input_folder
from ..workers import Loop

worker = Loop("input-folder", 600.0, lambda: input_folder.sweep(db.connect()))
