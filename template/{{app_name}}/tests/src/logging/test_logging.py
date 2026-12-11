import io
import logging
import re

import pytest

import src.logging
import src.logging.config as config
import src.logging.formatters as formatters
from tests.lib.assertions import assert_dict_contains

# Initialize logging from a clean state in each test, see the fixture
pytestmark = pytest.mark.usefixtures("without_existing_console_handler")


@pytest.fixture
def init_test_logger(caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("LOG_FORMAT", "human-readable")
    with src.logging.init("test_logging"):
        yield


@pytest.mark.parametrize(
    "log_format,expected_formatter",
    [
        ("human-readable", formatters.HumanReadableFormatter),
        ("json", formatters.JsonFormatter),
    ],
)
def test_init(caplog: pytest.LogCaptureFixture, monkeypatch, log_format, expected_formatter):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("LOG_FORMAT", log_format)

    with src.logging.init("test_logging"):
        records = caplog.records
        assert len(records) == 2
        assert re.match(
            r"^start test_logging: \w+ [0-9.]+ \w+, hostname \S+, pid \d+, user \d+\(\w+\)$",
            records[0].message,
        )
        assert re.match(r"^invoked as:", records[1].message)

        formatter_types = [type(handler.formatter) for handler in logging.root.handlers]
        assert expected_formatter in formatter_types


def test_init_nested_reuses_handler():
    def console_handlers() -> list[logging.Handler]:
        return [h for h in logging.root.handlers if isinstance(h, config._ConsoleHandler)]

    with src.logging.init("outer"):
        outer_handlers = console_handlers()
        assert len(outer_handlers) == 1

        with src.logging.init("inner"):
            assert console_handlers() == outer_handlers

        # Exiting the nested context doesn't remove the outer context's handler
        assert console_handlers() == outer_handlers

    assert console_handlers() == []


def test_log_exception(init_test_logger, caplog):
    logger = logging.getLogger(__name__)

    try:
        raise Exception("example exception")
    except Exception:
        logger.exception(
            "test log message %s", "example_arg", extra={"key1": "value1", "key2": "value2"}
        )

    last_record: logging.LogRecord = caplog.records[-1]

    assert last_record.message == "test log message example_arg"
    assert last_record.funcName == "test_log_exception"
    assert last_record.threadName == "MainThread"
    assert last_record.exc_text.startswith("Traceback (most recent call last)")
    assert last_record.exc_text.endswith("Exception: example exception")
    assert last_record.__dict__["key1"] == "value1"
    assert last_record.__dict__["key2"] == "value2"


@pytest.mark.parametrize(
    "args,extra,expected",
    [
        pytest.param(
            ("ssn: 123456789",),
            None,
            {"message": "ssn: *********"},
            id="pii in msg",
        ),
        pytest.param(
            ("pii",),
            {"foo": "bar", "tin": "123456789", "dashed-ssn": "123-45-6789"},
            {
                "message": "pii",
                "foo": "bar",
                "tin": "*********",
                "dashed-ssn": "*********",
            },
            id="pii in extra",
        ),
        pytest.param(
            ("%s %s", "text", "123456789"),
            None,
            {"message": "text *********"},
            id="pii in interpolation args",
        ),
        pytest.param(
            ("%d bytes", 123456789),
            None,
            {"message": "********* bytes"},
            id="pii in a number arg",
        ),
        pytest.param(
            ("user %(name)s", {"name": "bob"}),
            None,
            {"message": "user bob"},
            id="mapping args",
        ),
    ],
)
def test_mask_pii(init_test_logger, caplog: pytest.LogCaptureFixture, args, extra, expected):
    logger = logging.getLogger(__name__)

    logger.info(*args, extra=extra)

    assert len(caplog.records) == 1
    assert_dict_contains(caplog.records[0].__dict__, expected)


@pytest.mark.parametrize(
    "formatter",
    [formatters.HumanReadableFormatter(), formatters.JsonFormatter()],
    ids=["human-readable", "json"],
)
def test_mask_pii_in_exception(capsys: pytest.CaptureFixture, monkeypatch, formatter):
    # Use a separate logger, as pytest's log capturing handlers on the root logger
    # format the traceback before ours does, which would hide formatting errors
    logger = logging.getLogger("test_mask_pii_in_exception")
    monkeypatch.setattr(logger, "propagate", False)
    stream = io.StringIO()
    console_handler = config._ConsoleHandler(stream)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    try:
        raise ValueError("bad tin 123456789")
    except ValueError:
        logger.exception("failed")
    finally:
        logger.removeHandler(console_handler)

    output = stream.getvalue()
    assert "ValueError: bad tin *********" in output
    # Not in the log, or in an error printed when formatting the log fails
    assert "123456789" not in output + capsys.readouterr().err


def test_mask_pii_added_by_filters(capsys: pytest.CaptureFixture):
    # Data added by filters, like the request data from api_logger, is masked too,
    # even though those filters are added after logging is initialized
    def add_ssn(record: logging.LogRecord) -> bool:
        record.ssn = "123456789"
        return True

    with src.logging.init("test_logging"):
        console_handler = next(
            h for h in logging.root.handlers if isinstance(h, config._ConsoleHandler)
        )
        console_handler.addFilter(add_ssn)
        logging.getLogger(__name__).info("hello")

    output = capsys.readouterr().out
    assert "ssn=*********" in output or '"ssn":"*********"' in output
    assert "123456789" not in output
