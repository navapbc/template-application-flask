import dataclasses


@dataclasses.dataclass
class ValidationErrorDetail:
    type: str
    message: str = ""
    field: str | None = None
    # Returned to the caller in the response's errors, so don't put PII or other sensitive data here
    value: str | None = None
