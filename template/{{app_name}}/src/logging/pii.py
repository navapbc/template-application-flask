"""Mask PII from log records.

This module defines a filter that can be attached to a logger to mask PII
from log records. The filter is applied to all log records, and masks PII
that looks like social security numbers.

You can add the filter to a handler:

Example:
    import logging
    import src.logging.pii as pii

    handler = logging.StreamHandler()
    handler.addFilter(pii.mask_pii)
    logger = logging.getLogger(__name__)
    logger.addHandler(handler)

Or you can add the filter directly to a logger.
If adding the filter directly to a logger, take note that the filter
will not be called for child loggers.
See https://docs.python.org/3/library/logging.html#logging.Logger.propagate

Example:
    import logging
    import src.logging.pii as pii

    logger = logging.getLogger(__name__)
    logger.addFilter(pii.mask_pii)
"""

import logging
import re
from typing import Any


def mask_pii(record: logging.LogRecord) -> bool:
    # Check the message with its args filled in, eg. logger.info("ssn %s", ssn), rather
    # than masking each arg, as a masked arg can break the message's format, eg. a masked
    # number passed to %d. The args are only replaced when the message has PII.
    try:
        message = record.getMessage()
    except Exception:  # ruff: ignore[blind-except]
        # A broken log call, eg. the wrong number of args. Leave it for the formatter to
        # report, as an error raised here would be raised from the logging call itself.
        message = ""
    if TIN_RE.search(message):
        record.msg = _mask_pii(message)
        record.args = None

    # Format the traceback now so it gets masked below, as formatters use exc_text
    # instead of formatting exc_info again when it's set
    if record.exc_info and not record.exc_text:
        record.exc_text = logging.Formatter().formatException(record.exc_info)

    # Mask everything else on the record that looks like PII, eg. extra data.
    # Masking would turn args and exc_info into strings, which breaks formatting the log.
    record.__dict__ |= {
        key: _mask_pii_for_key(key, value)
        for key, value in record.__dict__.items()
        if key not in ("args", "exc_info")
    }
    return True


# Regular expression to match a tax identifier (SSN), 9 digits with optional dashes.
# Matches between word boundaries (\b), except when:
#  - Preceded by word character and dash (e.g. "ip-10-11-12-134")
#  - Followed by a dot and digit, for decimal numbers (e.g. 999000000.5)
# See https://docs.python.org/3/library/re.html#regular-expression-syntax
TIN_RE = re.compile(
    r"""
        \b          # word boundary
        (?<!\w-)    # not preceded by word character and dash
        (\d-?){8}   # digit then optional dash, 8 times
        \d          # last digit
        \b          # word boundary
        (?!\.\d)    # not followed by decimal point and digit (for decimal numbers)
    """,
    re.ASCII | re.VERBOSE,
)

ALLOW_NO_MASK = {
    "account_key",
    "count",
    "created",
    "hostname",
    "process",
    "thread",
}


def _mask_pii_for_key(key: str, value: Any | None) -> Any | None:
    """
    Mask the given value if it has the pattern of a tax identifier
    unless its key is one of the allowed values to avoid masking
    something that looks like an SSN but is known to be safe (like a timestamp)
    """
    if key in ALLOW_NO_MASK:
        return value
    return _mask_pii(value)


def _mask_pii(value: Any | None) -> Any | None:
    if TIN_RE.search(str(value)):
        return TIN_RE.sub("*********", str(value))
    return value
