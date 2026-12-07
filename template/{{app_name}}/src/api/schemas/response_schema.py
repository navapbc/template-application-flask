from apiflask import Schema, fields

from src.pagination.pagination_schema import PaginationInfoSchema


class ValidationErrorSchema(Schema):
    type = fields.String(metadata={"description": "The type of error"})
    message = fields.String(metadata={"description": "The message to return"})
    field = fields.String(metadata={"description": "The field that failed"})
    value = fields.String(metadata={"description": "The value that failed"})


class AbstractResponseSchema(Schema):
    message = fields.String(metadata={"description": "The message to return"})
    # In your response schema, always add a data field like so
    # data = fields.Nested(UserSchema(), ...)
    status_code = fields.Integer(metadata={"description": "The HTTP status code"}, dump_default=200)

    # TODO - should it error if data isn't supplied?


class WarningMixinSchema(Schema):
    warnings = fields.List(fields.Nested(ValidationErrorSchema()), dump_default=[])


class ErrorResponseSchema(Schema):
    errors = fields.List(fields.Nested(ValidationErrorSchema()), dump_default=[])


class PaginationMixinSchema(Schema):
    pagination_info = fields.Nested(
        PaginationInfoSchema(),
        metadata={"description": "The pagination information for paginated endpoints"},
    )
