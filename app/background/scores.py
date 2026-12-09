"""Automatic scores, in a process of their own, while the setting is on."""
from .. import context, prefs, scores

worker = scores.worker(context.settings)
prefs.on(("gallery.scores.on", "gallery.scores.threads"), lambda _: worker.restart())
