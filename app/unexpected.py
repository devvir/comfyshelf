"""What a request answers when the server fails in a way nobody foresaw: a sentence that says what to do, never the
bare "Internal Server Error".

- The database busy with another change ("database is locked"): 503, try again. Nothing is wrong, and nothing was done.
- Anything else: 500, with where the reason is. Run as ./shelf dev (the code mounted live), the answer also says what
  failed and where in ComfyShelf's code, so the browser's network tab is enough to see it. Otherwise that stays in the
  server's log: an error's words can hold a path or a prompt, and a shared machine's users are not shown the server's inside."""
from __future__ import annotations

import os
import sqlite3
import traceback
from pathlib import Path

from fastapi import Request
from fastapi.responses import JSONResponse

BUSY = "The library is busy with another change. Try again in a moment."
FAILED = "ComfyShelf could not do this. The server's log says why."
HERE = Path(__file__).resolve().parent


def dev() -> bool:
    return os.environ.get("RELOAD") == "1"


def where(exc: BaseException, most: int = 4) -> list[str]:
    """The last steps of ComfyShelf's own code that led to the error: file:line in function, the failing one last."""
    own = [f for f in traceback.extract_tb(exc.__traceback__) if HERE in Path(f.filename).resolve().parents]
    return [f"{Path(f.filename).resolve().relative_to(HERE.parent)}:{f.lineno} in {f.name}" for f in own[-most:]]


def answer(exc: BaseException) -> tuple[int, dict]:
    if isinstance(exc, sqlite3.OperationalError) and "locked" in str(exc).lower():
        return 503, {"detail": BUSY}
    if not dev():
        return 500, {"detail": FAILED}
    steps = where(exc)
    said = f"{type(exc).__name__}: {str(exc).strip() or 'no message'}"
    return 500, {"detail": f"ComfyShelf failed. {said[:600]}" + (f" At {steps[-1]}." if steps else ""), "debug": {"error": said[:2000], "where": steps}}


async def unexpected(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
    status, body = answer(exc)
    return JSONResponse(body, status_code=status)
