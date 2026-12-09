import logging

import click
import click.testing
import pytest

from src.cli.app_group import AppGroup
from src.task.background_task import background_task

logger = logging.getLogger(__name__)

# Set up logging from a clean state in each test, see the fixture
pytestmark = pytest.mark.usefixtures("without_existing_console_handler")


@click.group(cls=AppGroup)
def example_cli() -> None:
    pass


@example_cli.command("succeed")
@click.option("--count", type=int, default=1)
@background_task("succeed-task")
def succeed(count: int) -> None:
    logger.info("ran command", extra={"count": count})


@example_cli.command("fail")
@background_task("fail-task")
def fail() -> None:
    raise ValueError("example error")


@example_cli.command("interrupt")
@background_task("interrupt-task")
def interrupt() -> None:
    raise KeyboardInterrupt


@example_cli.command("exit")
@click.option("--code", type=int, required=True)
@background_task("exit-task")
def exit_with_code(code: int) -> None:
    click.get_current_context().exit(code)


@example_cli.command("prompt")
@click.option("--name", prompt=True)
@background_task("prompt-task")
def prompt(name: str) -> None:
    pass


@pytest.fixture(autouse=True)
def log_level(caplog):
    caplog.set_level(logging.INFO)


def invoke(args: list[str]) -> click.testing.Result:
    return click.testing.CliRunner().invoke(example_cli, args)


def get_task_records(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "src.task.background_task"]


def assert_task_records(caplog, task_name: str, messages: list[str]) -> list[logging.LogRecord]:
    task_records = get_task_records(caplog)
    assert [r.message for r in task_records] == messages
    assert [r.__dict__["task_name"] for r in task_records] == [task_name] * len(messages)
    return task_records


def test_success(caplog):
    result = invoke(["succeed", "--count", "3"])

    assert result.exit_code == 0, result.output
    assert_task_records(caplog, "succeed-task", ["Starting succeed-task", "Completed succeed-task"])

    command_record = next(r for r in caplog.records if r.message == "ran command")
    assert command_record.__dict__["count"] == 3
    assert command_record.__dict__["task_name"] == "succeed-task"


@pytest.mark.parametrize(
    "args,task_name,error_message",
    [
        pytest.param(["--nope"], "cli", "No such option '--nope'.", id="invalid group option"),
        pytest.param(
            ["succeed", "--count", "abc"],
            "succeed-task",
            "Invalid value for '--count': 'abc' is not a valid integer.",
            id="invalid command option",
        ),
        pytest.param(["nope"], "cli", "No such command 'nope'.", id="unknown command"),
        pytest.param([], "cli", "no command given", id="no command"),
    ],
)
def test_invalid_arguments(caplog, args, task_name, error_message):
    result = invoke(args)

    assert result.exit_code == 2
    task_records = assert_task_records(
        caplog,
        task_name,
        [
            f"Starting {task_name}",
            f"Invalid CLI invocation: {error_message}",
            "Task exited with failure",
        ],
    )
    assert task_records[1].levelno == logging.ERROR
    assert task_records[2].__dict__["task_exit_code"] == 2
    # click's usage message is still shown
    assert "Usage:" in result.stderr


def test_unhandled_exception(caplog):
    result = invoke(["fail"])

    assert result.exit_code == 1
    task_records = assert_task_records(
        caplog, "fail-task", ["Starting fail-task", "Task failed", "Task exited with failure"]
    )
    assert task_records[1].levelno == logging.ERROR
    assert isinstance(task_records[1].exc_info[1], ValueError)
    assert task_records[2].__dict__["task_exit_code"] == 1


def test_interrupted_while_running(caplog):
    result = invoke(["interrupt"])

    assert result.exit_code == 1
    task_records = assert_task_records(
        caplog,
        "interrupt-task",
        ["Starting interrupt-task", "Task interrupted", "Task exited with failure"],
    )
    assert task_records[1].levelno == logging.ERROR
    assert task_records[2].__dict__["task_exit_code"] == 1


def test_interrupted_at_option_prompt(caplog):
    # No input, so the prompt for --name gets EOF, which click treats the same as CTRL+C.
    # The prompt happens while parsing the arguments, before the command's task starts.
    result = invoke(["prompt"])

    assert result.exit_code == 1
    task_records = assert_task_records(
        caplog, "cli", ["Starting cli", "Task interrupted", "Task exited with failure"]
    )
    assert task_records[1].levelno == logging.ERROR
    assert task_records[2].__dict__["task_exit_code"] == 1


def test_ctx_exit_success(caplog):
    result = invoke(["exit", "--code", "0"])

    assert result.exit_code == 0
    assert_task_records(caplog, "exit-task", ["Starting exit-task", "Completed exit-task"])


def test_ctx_exit_failure(caplog):
    result = invoke(["exit", "--code", "3"])

    assert result.exit_code == 3
    task_records = assert_task_records(
        caplog, "exit-task", ["Starting exit-task", "Task exited with failure"]
    )
    assert task_records[1].__dict__["task_exit_code"] == 3


@pytest.mark.parametrize("args", [["--help"], ["succeed", "--help"]])
def test_help(caplog, args):
    result = invoke(args)

    assert result.exit_code == 0
    assert "Usage:" in result.output
    assert get_task_records(caplog) == []
