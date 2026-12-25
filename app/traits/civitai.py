"""What Civitai says a file is, for the ones it was asked about (Explore > Installed > Identify): the base model its
maker gave it. Asked by the file's content, so a renamed file is found all the same."""
from __future__ import annotations

import functools

from .. import families
from . import workflows
from ._base import Source


class Civitai(Source):
    rank = 30

    @functools.cached_property
    def _bases(self) -> dict[str, str]:
        if self.c is None:
            return {}
        rows = self.c.execute("SELECT f.path, json_extract(i.info, '$.base') AS base FROM model_files f JOIN model_info i ON i.sha256 = f.sha256 WHERE i.info IS NOT NULL")
        return {r["path"].partition("/")[2]: r["base"] for r in rows if r["base"]}

    def family(self, file):
        family = families.of_base(self._bases.get(file.replace("\\", "/")))
        return (family, "civitai") if family else None

    def starts(self, file):
        return workflows.starts_of(self._bases.get(file.replace("\\", "/"), ""), "civitai")


SOURCE = Civitai
