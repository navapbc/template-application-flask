"""Module for adding standard logging functionality to a FastAPI app.

This module adds extra data to all log messages. App data such as the app name,
and request data such as the request method, route, and query parameters, are
added to the log record.

This module also configures the app to log the start and end of every request.

Usage (create_app() in src/app.py already does this):
    import src.logging
    import src.logging.api_logger as api_logger

    src.logging.init(__package__)
    api_logger.init_app(logging.root, app, app_name="my_app")

Pass the root logger, after src.logging.init() has added its handler to it. The
extra data is added by filters on the given logger's handlers, so a logger with no
handlers (like one from logging.getLogger(__name__)) adds nothing, and neither
does any handler added to the root logger afterwards.

To add your own data to logs, use:
    add_extra_data_to_current_request_logs() for the rest of the current request
    add_extra_data_to_global_logs() for the rest of the process

Things to know about log data outside of a single request:
    * Global log data is never cleared, so anything added stays for the rest of the
      process, eg. the task_name that background_task adds. Use this for
      anything that you want to be the same for an entire process like the environment,
      task name, or a run ID.
    * Threads you start yourself don't get the current request's log data, and
      add_extra_data_to_current_request_logs() raises an error in them.
    * Starlette BackgroundTasks run before "end request" is logged, so the
      response.time_ms of that log includes the time they took.
"""

import logging
import os
import time
import uuid
from contextvars import ContextVar
from dataclasses import dataclass, field

from fastapi import FastAPI, Request
from starlette.datastructures import Headers, QueryParams
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

_GLOBAL_LOG_CONTEXT: dict = {}


@dataclass
class _RequestLogContext:
    # Extra data added to every log record for the request
    extra: dict = field(default_factory=dict)
    # Whether the "start request" message has been logged yet, see _log_start_request
    start_request_logged: bool = False


# Holds the log context for the current request. A new one is set at the start
# of every request. Sync routes and dependencies run in a threadpool with a *copy*
# of the context, so the object is mutated in place (rather than the var being re-set)
# to make changes made there visible to the rest of the request.
_REQUEST_LOG_CONTEXT: ContextVar[_RequestLogContext | None] = ContextVar(
    "request_log_context", default=None
)


def init_general_logging(app_logger: logging.Logger, app_name: str) -> None:
    """Initialize logging that doesn't depend on an API app

    Adds the global and request log data to every log record from app_logger's
    handlers (see the module docstring for which logger to pass), and adds the
    app name and environment to the global log data.

    There's generally no need to call this directly. init_app calls it for the API,
    and background_task calls it for processes that run outside of the API, like CLI
    commands and migrations run with `make db-migrate`.
    """
    # Need to add filters to each of the handlers rather than to the logger itself, since
    # messages are passed directly to the ancestor loggers' handlers bypassing any filters
    # set on the ancestors.
    # See https://docs.python.org/3/library/logging.html#logging.Logger.propagate
    for handler in app_logger.handlers:
        handler.addFilter(_add_global_context_info_to_log_record)
        handler.addFilter(_add_request_context_info_to_log_record)

    # Add some metadata to all log messages globally
    add_extra_data_to_global_logs({
        "app.name": app_name,
        "app_name": "api",
        "environment": os.environ.get("ENVIRONMENT"),
    })

    app_logger.info("initialized api logger")


def init_app(app_logger: logging.Logger, app: FastAPI, app_name: str) -> None:
    """Initialize logging for the API app.

    Adds app data and request data to every log record using log filters.
    See https://docs.python.org/3/howto/logging-cookbook.html#using-filters-to-impart-contextual-information

    Also adds RequestLoggingMiddleware to the app, which logs the start and end of
    every request.

    create_app() in src/app.py already calls this, see the module docstring for usage.
    """
    app.add_middleware(RequestLoggingMiddleware)

    init_general_logging(app_logger, app_name)


def add_extra_data_to_global_logs(data: dict[str, str | int | float | bool | None]) -> None:
    """Add metadata to all logs for the rest of the lifecycle of this app process"""
    global _GLOBAL_LOG_CONTEXT
    _GLOBAL_LOG_CONTEXT.update(data)


def add_extra_data_to_current_request_logs(
    data: dict[str, str | int | float | bool | None],
) -> None:
    """Add data to every log record for the current request."""
    request_log_context = _REQUEST_LOG_CONTEXT.get()
    if request_log_context is None:
        raise Exception("Must be in a request context")

    request_log_context.extra.update(data)


# async (without awaiting anything) so FastAPI runs it on the event loop instead of the threadpool
async def add_route_to_request_logs(request: Request) -> None:  # ruff: ignore[unused-async]
    """
    App-level dependency that adds the path template of the matched route,
    eg. /v1/users/{user_id}, to every log for the rest of the request,
    and then logs the "start request" message.

    Routing happens after our middleware runs, so the route isn't known when the
    request starts. As a dependency it runs once the route has been matched,
    before any other dependencies or the route itself. Logging "start request" here
    rather than in the middleware means that message includes the route as well.

    Must be added to the app's dependencies:

        app = FastAPI(dependencies=[Depends(api_logger.add_route_to_request_logs)])

    Requests that don't match a route never reach this, so RequestLoggingMiddleware
    logs "start request" itself right before "end request" for those.
    """
    add_extra_data_to_current_request_logs({"request.url_rule": request.scope["route"].path})
    _log_start_request()


def _log_start_request() -> None:
    """Log the "start request" message, if it hasn't been already for this request"""
    request_log_context = _REQUEST_LOG_CONTEXT.get()
    if request_log_context is None or request_log_context.start_request_logged:
        return

    request_log_context.start_request_logged = True
    logger.info("start request")


class RequestLoggingMiddleware:
    """ASGI middleware that sets up the per-request log context
    and logs the start and end of every request.

    Additional info about the request will be in the `extra` field
    added by `_add_request_context_info_to_log_record`
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Only want to wrap logging for requests
        # Some other starlette contexts like lifespan (startup/shutdown)
        # and websocket are filtered out by this.
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Add request context to all subsequent logs
        # by storing them in the request log context
        # Each request has a separately maintained context
        token = _REQUEST_LOG_CONTEXT.set(_RequestLogContext(extra=_get_request_context_info(scope)))

        start_time = time.perf_counter()
        response_extra: dict = {}

        # Wrap the request handler to pull values out for logging
        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = Headers(raw=message["headers"])
                content_type = headers.get("content-type")
                content_length = headers.get("content-length")
                response_extra.update({
                    "response.status_code": message["status"],
                    "response.content_length": int(content_length) if content_length else None,
                    "response.content_type": content_type,
                    "response.mimetype": content_type.split(";")[0] if content_type else None,
                })
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            # Unhandled errors are turned into a 500 by the outermost error middleware
            response_extra.setdefault("response.status_code", 500)
            logger.exception("Unhandled exception", extra=response_extra)
            raise
        finally:
            response_extra["response.time_ms"] = (time.perf_counter() - start_time) * 1000
            # If the request never reached a route (eg. a 404), "start request"
            # wasn't logged yet, so log it now to keep the pair of messages
            _log_start_request()
            logger.info("end request", extra=response_extra)
            _REQUEST_LOG_CONTEXT.reset(token)


def _get_request_context_info(scope: Scope) -> dict:
    headers = Headers(scope=scope)
    data = {
        "request.id": headers.get("x-amzn-requestid", ""),
        "request.method": scope["method"],
        "request.path": scope["path"],
        # An ID that links all of a request together
        "request.internal_id": str(uuid.uuid4()),
    }

    # Add query parameter data in the format request.query.<key> = <value>
    # For example, the query string ?foo=bar&baz=qux would be added as
    # request.query.foo = bar and request.query.baz = qux
    # PII should be kept out of the URL, as URLs are logged in access logs.
    # With that assumption, it is safe to log query parameters.
    for key, value in QueryParams(scope["query_string"]).items():
        data[f"request.query.{key}"] = value
    return data


def _add_request_context_info_to_log_record(record: logging.LogRecord) -> bool:
    """Add request context data to the log record.

    If there is no request context, then do not add any data.
    """
    request_log_context = _REQUEST_LOG_CONTEXT.get()
    if request_log_context is not None:
        record.__dict__.update(request_log_context.extra)

    return True


def _add_global_context_info_to_log_record(record: logging.LogRecord) -> bool:
    global _GLOBAL_LOG_CONTEXT
    record.__dict__ |= _GLOBAL_LOG_CONTEXT

    return True
