"""
Exception handlers that make every error response use the same
format as our successful responses (see ApiResponseSchema).
"""

import logging
from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from src.api.route_utils import ApiError
from src.api.schemas.response_schema import ApiResponseSchema, ValidationErrorSchema

logger = logging.getLogger(__name__)

# Document that errors are returned in our standard response format
# rather than FastAPI's default, for use in a route's `responses`
ERROR_RESPONSE = {"model": ApiResponseSchema[None]}


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)


def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    errors = []
    if isinstance(exc, ApiError):
        errors = [ValidationErrorSchema.model_validate(e) for e in exc.validation_issues]

    return error_response(exc.status_code, exc.detail, errors, exc.headers)


def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = []
    for error in exc.errors():
        # The first part of the location is where the field was (body, path, query, header)
        field = ".".join(str(part) for part in error["loc"][1:])
        errors.append(
            ValidationErrorSchema(
                type=error["type"],
                message=error["msg"],
                field=field or None,
                # A missing field has no value, its input is the whole object it's missing
                # from (eg. the request body), so don't echo that back for every missing field
                value=None if error["type"] == "missing" else error.get("input"),
            )
        )

    logger.info(
        "Request validation failed",
        extra={"validation_errors": ",".join(f"{e.field}:{e.type}" for e in errors)},
    )
    return error_response(422, "Validation error", errors)


def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # The error is already logged by RequestLoggingMiddleware (as "Unhandled exception"),
    # and is raised again after this handler builds the response, so the server logs
    # it as well. So it isn't logged here.
    return error_response(500, None, [])


def error_response(
    status_code: int,
    message: str | None,
    errors: list[ValidationErrorSchema],
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ApiResponseSchema[None](
        message=message or HTTPStatus(status_code).phrase,
        data=None,
        status_code=status_code,
        errors=errors,
    )
    return JSONResponse(body.model_dump(mode="json"), status_code=status_code, headers=headers)
