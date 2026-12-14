"""The key the engine asks of every request (SHELF_TOKEN, app/shelf_token.py): the engine listens on this machine
only, but any user or program on it reaches the port, and a workflow can read and write files as the engine's user.
ComfyShelf sends the key as a header. ComfyUI's own page, opened in a browser, is given it once in its address
(./shelf comfyui prints that link) and keeps it in a cookie."""
from __future__ import annotations

import hmac
import os

COOKIE = "shelf_token"
QUERY = "shelf_token"


def ask_the_key(prompt_server) -> bool:
    """The check, on every route of the engine (ComfyUI's and its node packs'). False: no key set, nothing asked."""
    token = os.environ.get("SHELF_TOKEN", "")
    if not token:
        return False
    from aiohttp import web

    def given(request) -> str:
        return request.headers.get("X-Shelf-Token") or request.cookies.get(COOKIE) or ""

    @web.middleware
    async def key(request, handler):
        if hmac.compare_digest(given(request), token):
            return await handler(request)
        if request.method == "GET" and hmac.compare_digest(request.query.get(QUERY, ""), token):
            # the link ./shelf comfyui prints: the cookie, and the same page without the key in its address
            rest = {k: v for k, v in request.query.items() if k != QUERY}
            moved = web.HTTPFound(str(request.rel_url.with_query(rest)))
            moved.set_cookie(COOKIE, token, httponly=True, samesite="Strict")
            raise moved
        return web.Response(status=401, text="This engine belongs to ComfyShelf. To open ComfyUI's page, use the link that ./shelf comfyui prints.")

    prompt_server.app.middlewares.append(key)
    return True
