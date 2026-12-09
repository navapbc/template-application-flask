from collections.abc import Mapping
from typing import Never

from fastapi import HTTPException

from src.api.response import ValidationErrorDetail


class ApiError(HTTPException):
    """
    An HTTPException that also carries any validation issues, which
    our error handlers (see src/api/error_handlers.py) include in the response.
    """

    def __init__(
        self,
        status_code: int,
        message: str | None = None,
        headers: Mapping[str, str] | None = None,
        validation_issues: list[ValidationErrorDetail] | None = None,
    ):
        super().__init__(status_code=status_code, detail=message, headers=headers)
        self.validation_issues = validation_issues or []


def raise_api_error(
    status_code: int,
    message: str | None = None,
    headers: Mapping[str, str] | None = None,
    validation_issues: list[ValidationErrorDetail] | None = None,
) -> Never:
    """
    Stop processing the request and return an error response with the given status code.

    Can be called from anywhere during a request (routes, dependencies, services)
    """
    raise ApiError(status_code, message, headers, validation_issues)
