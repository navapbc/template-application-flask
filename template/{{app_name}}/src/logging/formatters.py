"""Log formatters for the API.

This module defines two formatters, JsonFormatter for machine-readable logs to
be used in production, and HumanReadableFormatter for human readable logs to
be used used during development.

See https://docs.python.org/3/library/logging.html#formatter-objects
"""

import json
import logging
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

import src.logging.decodelog as decodelog


def json_encoder(obj: Any) -> Any:
    """
    Convert the values that json can't serialize itself when logs are written as JSON.
    Anything not handled below, eg. Decimal, UUID or an exception, is converted with str().

    The recommended approach from the JSON docs is to call the default method from
    JSONEncoder to error on anything not defined. We choose not to, as we want to give
    a best effort for every value to be serialized for the logs.
    https://docs.python.org/3/library/json.html

    If a type you are logging doesn't make sense as a string, add it below, but be
    aware that the format needs to be parseable by whatever tools you are using
    to ingest logs and metrics.
    """
    if isinstance(obj, datetime | date):
        return obj.isoformat()
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, set):
        return list(obj)
    return str(obj)


class JsonFormatter(logging.Formatter):
    """A logging formatter which formats each line as JSON."""

    def format(self, record: logging.LogRecord) -> str:
        # logging.Formatter.format adds the `message` attribute to the LogRecord
        # see https://github.com/python/cpython/blob/main/Lib/logging/__init__.py#L690-L720
        super().format(record)

        # Leave out exc_info, as exc_text already has the formatted traceback, and exc_info
        # would only add the raw exception message, which isn't masked for PII
        log = {key: value for key, value in record.__dict__.items() if key != "exc_info"}
        return json.dumps(log, separators=(",", ":"), default=json_encoder)


HUMAN_READABLE_FORMATTER_DEFAULT_MESSAGE_WIDTH = decodelog.DEFAULT_MESSAGE_WIDTH


class HumanReadableFormatter(logging.Formatter):
    """A logging formatter which formats each line
    as color-code human readable text
    """

    message_width: int

    def __init__(self, message_width: int = HUMAN_READABLE_FORMATTER_DEFAULT_MESSAGE_WIDTH):
        super().__init__()
        self.message_width = message_width

    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        return decodelog.format_line(
            datetime.fromtimestamp(record.created, tz=timezone.utc),
            record.name,
            record.funcName,
            record.levelname,
            message,
            record.__dict__,
            message_width=self.message_width,
        )
