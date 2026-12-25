"""What a model makes when neither its templates nor its name say: what it starts from, where the file or Civitai says
a video model starts from one thing only, or else everything its family makes."""
from __future__ import annotations

import functools

from . import workflows
from ._base import Source
from .civitai import Civitai
from .file import File


class Least(Source):
    rank = 90

    @functools.cached_property
    def _asked(self) -> list[Source]:
        return [File(self.c), Civitai(self.c)]

    def kinds(self, file, family):
        can = workflows.of_family(self.c, family)
        starts, how = next((x for s in self._asked if (x := s.starts(file))), (None, ""))
        return ([starts], how) if starts and starts in can else (can, "family")


SOURCE = Least
