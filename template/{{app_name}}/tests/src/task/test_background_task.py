import logging
import sys

import click
import pytest

import src.logging.config as logging_config
from src.task.background_task import background_task, get_background_task_name

# Set up logging from a clean state in each test, see the fixture
pytestmark = pytest.mark.usefixtures("without_existing_console_handler")


def console_handlers() -> list[logging.Handler]:
    return [h for h in logging.root.handlers if isinstance(h, logging_config._ConsoleHandler)]


@pytest.fixture(autouse=True)
def log_level(caplog):
    caplog.set_level(logging.INFO)


def get_task_records(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "src.task.background_task"]


def assert_exit_record(record: logging.LogRecord, exit_code: int) -> None:
    """Check the "Task exited with failure" record logged at the end of every failed task"""
    assert record.message == "Task exited with failure"
    assert record.levelno == logging.ERROR
    assert record.__dict__["task_exit_code"] == exit_code
    assert "task_duration_ms" in record.__dict__


def test_background_task_success(caplog):
    @background_task("example-task")
    def task(value: int) -> int:
        logging.getLogger(__name__).info("inside task")
        return value * 2

    assert task(21) == 42

    task_records = get_task_records(caplog)
    assert [r.message for r in task_records] == ["Starting example-task", "Completed example-task"]
    assert task_records[1].__dict__["task_duration_ms"] >= 0

    inside_record = next(r for r in caplog.records if r.message == "inside task")
    assert inside_record.__dict__["task_name"] == "example-task"
    assert inside_record.__dict__["app.name"] == "example-task"


def test_background_task_failure(caplog):
    @background_task("example-task")
    def task() -> None:
        raise ValueError("example error")

    with pytest.raises(SystemExit) as exc_info:
        task()

    assert exc_info.value.code == 1

    task_records = get_task_records(caplog)
    assert [r.message for r in task_records] == [
        "Starting example-task",
        "Task failed",
        "Task exited with failure",
    ]
    failed_record = task_records[1]
    assert failed_record.levelno == logging.ERROR
    assert failed_record.exc_info is not None
    assert isinstance(failed_record.exc_info[1], ValueError)
    assert_exit_record(task_records[2], 1)


@pytest.mark.parametrize("exit_code", [0, None])
def test_background_task_sys_exit_success(caplog, exit_code):
    @background_task("example-task")
    def task() -> None:
        sys.exit(exit_code)

    with pytest.raises(SystemExit) as exc_info:
        task()

    assert exc_info.value.code == exit_code

    task_records = get_task_records(caplog)
    assert [r.message for r in task_records] == ["Starting example-task", "Completed example-task"]
    assert "task_duration_ms" in task_records[1].__dict__


def test_background_task_sys_exit_failure(caplog):
    @background_task("example-task")
    def task() -> None:
        sys.exit(2)

    with pytest.raises(SystemExit) as exc_info:
        task()

    assert exc_info.value.code == 2

    task_records = get_task_records(caplog)
    assert [r.message for r in task_records] == [
        "Starting example-task",
        "Task exited with failure",
    ]
    assert task_records[1].exc_info is None
    assert_exit_record(task_records[1], 2)


@pytest.mark.parametrize("exit_code", [0, 3])
def test_background_task_click_exit(caplog, exit_code):
    # click's ctx.exit(code) raises click.exceptions.Exit
    @background_task("example-task")
    def task() -> None:
        raise click.exceptions.Exit(exit_code)

    with pytest.raises(SystemExit) as exc_info:
        task()

    assert exc_info.value.code == exit_code

    task_records = get_task_records(caplog)
    if exit_code == 0:
        assert [r.message for r in task_records] == [
            "Starting example-task",
            "Completed example-task",
        ]
    else:
        assert [r.message for r in task_records] == [
            "Starting example-task",
            "Task exited with failure",
        ]
        assert_exit_record(task_records[1], exit_code)


def test_background_task_click_exception(caplog, capsys):
    @background_task("example-task")
    def task() -> None:
        raise click.BadParameter("must be positive", param_hint="'--count'")

    with pytest.raises(SystemExit) as exc_info:
        task()

    assert exc_info.value.code == 2

    task_records = get_task_records(caplog)
    assert [r.message for r in task_records] == [
        "Starting example-task",
        "Invalid CLI invocation: Invalid value for '--count': must be positive",
        "Task exited with failure",
    ]
    assert task_records[1].levelno == logging.ERROR
    assert task_records[1].exc_info is None
    assert_exit_record(task_records[2], 2)
    # click's error message is still shown
    assert "Error: Invalid value for '--count': must be positive" in capsys.readouterr().err


@pytest.mark.parametrize("error", [KeyboardInterrupt(), click.Abort()])
def test_background_task_interrupted(caplog, error):
    @background_task("example-task")
    def task() -> None:
        raise error

    with pytest.raises(SystemExit) as exc_info:
        task()

    assert exc_info.value.code == 1

    task_records = get_task_records(caplog)
    assert [r.message for r in task_records] == [
        "Starting example-task",
        "Task interrupted",
        "Task exited with failure",
    ]
    assert task_records[1].levelno == logging.ERROR
    assert_exit_record(task_records[2], 1)


def test_get_background_task_name():
    @background_task("example-task")
    def task() -> None:
        pass

    def not_a_task() -> None:
        pass

    assert get_background_task_name(task) == "example-task"
    assert get_background_task_name(not_a_task) is None
    assert get_background_task_name(None) is None


def test_background_task_removes_console_handler():
    handler_counts_during_task = []

    @background_task("example-task")
    def task() -> None:
        handler_counts_during_task.append(len(console_handlers()))

    task()

    assert handler_counts_during_task == [1]
    assert console_handlers() == []


def test_background_task_wrapped_is_undecorated():
    def task() -> None:
        raise ValueError("example error")

    decorated = background_task("example-task")(task)

    assert decorated.__wrapped__ is task  # type: ignore[attr-defined]
    with pytest.raises(ValueError):
        decorated.__wrapped__()  # type: ignore[attr-defined]
