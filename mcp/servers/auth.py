"""Shared plumbing for the HTTP MCP servers: auth, actor lookup, error shaping.

Each request must carry `Authorization: Bearer <token>`. The middleware rejects
unknown tokens with 401; tools then resolve the same header to an Actor and pass
it to the service layer, which makes every authorization decision.
"""

import functools
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # allow `python servers/x.py`
    sys.path.insert(0, str(ROOT))

from starlette.middleware.base import BaseHTTPMiddleware  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402

from common.actors import Actor, resolve  # noqa: E402
from common.care.core import CareError  # noqa: E402


class BearerAuth(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if resolve(request.headers.get("authorization")) is None:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)


def current_actor(ctx) -> Actor:
    request = ctx.request_context.request
    actor = resolve(request.headers.get("authorization")) if request is not None else None
    if actor is None:  # middleware already blocks this; defence in depth
        raise CareError("UNAUTHENTICATED", "No valid bearer token.")
    return actor


def care_tool(fn):
    """Return domain errors as data so the agent can explain them instead of crashing."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except CareError as exc:
            return exc.to_dict()

    return wrapper


def serve_http(mcp, port: int) -> None:
    """Run a FastMCP server over streamable HTTP behind BearerAuth."""
    import uvicorn

    app = mcp.streamable_http_app()
    app.add_middleware(BearerAuth)
    uvicorn.run(app, host=os.getenv("MCP_HOST", "127.0.0.1"), port=port, log_level="warning")
