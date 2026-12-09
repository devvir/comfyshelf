"""What every answer is built from: Out (a key a route sends without declaring it is an error under STRICT)."""
from __future__ import annotations

import os
from typing import Any

from pydantic import BaseModel, ConfigDict

STRICT = os.environ.get("COMFYSHELF_STRICT_API") == "1"
Json = dict[str, Any]


class Out(BaseModel):
    model_config = ConfigDict(extra="forbid" if STRICT else "allow")


class Ok(Out):
    ok: bool
