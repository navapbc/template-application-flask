from typing import Any

from pydantic import Field

from src.api.schemas.base_schema import ResponseSchema
from src.api.schemas.pagination_schema import PaginationInfoSchema


class ValidationErrorSchema(ResponseSchema):
    type: str = Field(description="The type of error")
    message: str = Field(default="", description="The message to return")
    field: str | None = Field(default=None, description="The field that failed")
    value: Any | None = Field(default=None, description="The value that failed")


class WarningMixinSchema(ResponseSchema):
    warnings: list[ValidationErrorSchema] = Field(
        default_factory=list, description="Non-fatal issues found while processing the request"
    )


class ErrorMixinSchema(ResponseSchema):
    errors: list[ValidationErrorSchema] = Field(
        default_factory=list, description="Errors found while processing the request"
    )


class ApiResponseSchema[T](WarningMixinSchema, ErrorMixinSchema):
    """
    The response wrapper for every endpoint that returns data.

    Rather than subclassing this, parametrize it with the schema of the data, eg:

        def my_route(...) -> ApiResponseSchema[UserSchema]:

    For endpoints that don't return any data, use ApiResponseSchema[None]
    """

    message: str = Field(description="The message to return")
    data: T
    status_code: int = Field(default=200, description="The HTTP status code")


class PaginatedApiResponseSchema[T](ApiResponseSchema[list[T]]):
    """
    The response wrapper for paginated endpoints, data is a list of the given schema, eg:

        def my_route(...) -> PaginatedApiResponseSchema[UserSchema]:
    """

    pagination_info: PaginationInfoSchema = Field(
        description="The pagination information for paginated endpoints"
    )
