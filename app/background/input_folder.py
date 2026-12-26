"""The engine's input folder swept every ten minutes (app/input_folder.py): what no job needs, once old enough. The parts cut out
of pictures for jobs (app/cutting.py), the same."""
from .. import context, cutting, db, input_folder
from ..workers import Loop



def tick() -> None:
    input_folder.sweep(db.connect())
    cutting.sweep(db.connect(), context.settings.data_dir)


worker = Loop("input-folder", 600.0, tick)
