"""What the app knows of an image besides how it was made: when it was made, whether its file says how, whether it
is in the trash, what automatic enhancement decided."""
from .. import Attribute, Module, Show

S = "system"
AUTO = {"waiting": "waiting", "passed": "would pass (dry run)", "failed": "failed", "queued": "enhanced", "error": "couldn't queue", "skipped": "skipped"}
MODULE = Module("core_status", "Status", builtin=True, attributes=(
    Attribute("auto", "Auto enhance", "choice", S, options={"choices": AUTO}, show=Show(sidebar=40)),
    Attribute("made", "Made", "date", S, show=Show(sidebar=120, panel=True)),
    Attribute("meta", "Images", "choice", S, options={"choices": {"with": "with metadata", "without": "without", "": "all", "trash": "trash"}, "default": "with"},
              show=Show(sidebar=130)),
))
