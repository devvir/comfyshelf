"""The model archive's moves (app/archive.py), one at a time: woken when one is asked for, else every half minute
(the archive's drive may have been mounted since)."""
from .. import archive
from ..workers import Loop

worker = Loop("archive", 30.0, archive.work)
