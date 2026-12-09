"""Automatic enhancement: new images judged, and those that pass queued."""
from .. import auto, context

worker = auto.worker(lambda: context.comfy_client)
