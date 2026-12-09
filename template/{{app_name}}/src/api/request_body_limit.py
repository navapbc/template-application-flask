"""
Middleware that rejects requests with a body larger than a configured size.

Why not FastAPI's built-in limit?
---------------------------------
FastAPI has a built-in `FastAPI(max_body_size=...)` option (from Starlette's
RequestBodyLimitMiddleware), but it doesn't reject a request before it runs.
It only checks the size when the body is read, and when the Content-Length is too
large it replaces whatever response the app sends with a 413.

For routes that read the body (eg. any with a pydantic request model) that works
fine, the body is read before the route runs so the route never runs. But for a
route that doesn't read the body, eg. a `DELETE /v1/users/{user_id}` with
no request model, the route runs completely, including any DB changes it commits,
and only then is its response swapped for a 413. So:

* The client is told the request failed when it actually succeeded
* Our request logs record the route's response (eg. a 200) rather than the 413

This middleware instead rejects a request whose Content-Length is too large before
it reaches the app, so no route ever runs for it. Requests without a Content-Length
(the body is sent in chunks) can only be checked as the body is read, the same as
FastAPI's limit.

It also means the 413 uses our standard error response format, where FastAPI's
limit responds with plain text "Content Too Large".
"""

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.api.error_handlers import error_response
from src.api.route_utils import ApiError

REQUEST_TOO_LARGE_MESSAGE = "Content Too Large"


class RequestBodyLimitMiddleware:
    def __init__(self, app: ASGIApp, max_body_size: int) -> None:
        self.app = app
        self.max_body_size = max_body_size

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # If the client says up front that the body is too large, reject it
        # without reading it or passing the request on to the app
        content_length = Headers(scope=scope).get("content-length")
        if content_length is not None and content_length.isdigit():
            if int(content_length) > self.max_body_size:
                response = error_response(413, REQUEST_TOO_LARGE_MESSAGE, [])
                await response(scope, receive, send)
                return

        # Otherwise (eg. the body is sent in chunks without a Content-Length, or the header
        # is wrong) count the bytes as the app reads the body. The error is raised while
        # FastAPI reads the body, so it's turned into a response by our error handlers.
        total_size = 0

        async def receive_with_limit() -> Message:
            nonlocal total_size
            message = await receive()
            if message["type"] == "http.request":
                total_size += len(message.get("body", b""))
                if total_size > self.max_body_size:
                    raise ApiError(413, REQUEST_TOO_LARGE_MESSAGE)
            return message

        await self.app(scope, receive_with_limit, send)
