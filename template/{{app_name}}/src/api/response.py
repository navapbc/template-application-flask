import dataclasses


@dataclasses.dataclass
class ValidationErrorDetail:
    type: str
    message: str = ""
    field: str | None = None
    value: str | None = None  # Do not store PII data here, as it gets logged in some cases


class ValidationException(Exception):
    __slots__ = ["data", "errors", "message"]

    def __init__(
        self,
        errors: list[ValidationErrorDetail],
        message: str = "Invalid request",
        data: dict | list[dict] | None = None,
    ):
        self.errors = errors
        self.message = message
        self.data = data or {}
