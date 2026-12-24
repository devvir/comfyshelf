from dataclasses import dataclass, replace

from ..errors import EditError
from ..model import Project
from . import Edit


@dataclass(frozen=True)
class Rename(Edit):
    name = "rename"
    label = "Rename"
    to: str

    def change(self, project: Project, ids) -> Project:
        if not self.to.strip():
            raise EditError("A project needs a name.")
        return replace(project, name=self.to.strip())
