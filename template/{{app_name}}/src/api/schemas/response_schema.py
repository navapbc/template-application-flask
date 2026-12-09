from typing import Any, get_args, get_origin

from pydantic import Field

from src.api.schemas.base_schema import ResponseSchema
from src.api.schemas.pagination_schema import PaginationInfoSchema


def _get_schema_name(param: Any) -> str:
    """
    Build an OpenAPI-safe name for the type a response schema is parametrized with, eg:

        UserSchema       -> "UserSchema"
        list[UserSchema] -> "UserSchemaList"
        None             -> "NullData"
    """
    if param is None or param is type(None):
        return "NullData"

    origin = get_origin(param)
    if origin is not None:
        arg_names = "".join(_get_schema_name(arg) for arg in get_args(param))
        return f"{arg_names}{origin.__name__.capitalize()}"

    return param.__name__


class ValidationErrorSchema(ResponseSchema):
    type: str = Field(description="The type of error")
    message: str = Field(default="", description="The message to return")
    field: str | None = Field(default=None, description="The field that failed")
    value: str | None = Field(default=None, description="The value that failed")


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

        @blueprint.output(ApiResponseSchema[UserSchema])

    For endpoints that don't return any data, use ApiResponseSchema[None]
    """

    message: str = Field(description="The message to return")
    data: T
    status_code: int = Field(default=200, description="The HTTP status code")

    @classmethod
    def model_parametrized_name(cls, params: tuple[Any, ...]) -> str:
        # Pydantic would name this "ApiResponseSchema[UserSchema]", which isn't
        # a valid OpenAPI component name, so name it "UserSchemaResponse" instead
        return f"{_get_schema_name(params[0])}Response"


class PaginatedApiResponseSchema[T](ApiResponseSchema[list[T]]):
    """
    The response wrapper for paginated endpoints, data is a list of the given schema, eg:

        @blueprint.output(PaginatedApiResponseSchema[UserSchema])
    """

    pagination_info: PaginationInfoSchema = Field(
        description="The pagination information for paginated endpoints"
    )

    @classmethod
    def model_parametrized_name(cls, params: tuple[Any, ...]) -> str:
        return f"{_get_schema_name(params[0])}PaginatedResponse"
