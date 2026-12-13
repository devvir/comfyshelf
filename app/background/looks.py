"""What the measures of likeness keep of each image (app/looks), worked out in the background: at once when images
arrive, and for the images the library already had."""
from .. import context, looks
from ..workers import Loop

worker = Loop("looks", lambda: 0.05 if looks.pending() else 0.5, lambda: looks.work(context.settings.thumb_dir))
