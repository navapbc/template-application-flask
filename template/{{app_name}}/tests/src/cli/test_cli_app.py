import io
import logging

import click
import pytest

from src.cli.cli_app import run
from src.cli.commands.registry import cli
from src.task.background_task import background_task

logger = logging.getLogger(__name__)


@click.command("succeed")
@click.option("--count", type=int, default=1)
@background_task("succeed-task")
def succeed(count: int) -> None:
    logger.info("ran command", extra={"count": count})


@click.command("fail")
@background_task("fail-task")
def fail() -> None:
    raise ValueError("example error")


@click.command("prompt")
@click.option("--name", prompt=True)
@background_task("prompt-task")
def prompt(name: str) -> None:
    pass


@pytest.fixture
def example_commands(monkeypatch):
    """Add the example commands above to the CLI for the test"""
    monkeypatch.setitem(cli.commands, "succeed", succeed)
    monkeypatch.setitem(cli.commands, "fail", fail)
    monkeypatch.setitem(cli.commands, "prompt", prompt)


@pytest.fixture
def run_setup(without_existing_console_handler, example_commands, caplog):
    caplog.set_level(logging.INFO)


def get_task_records(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "src.task.background_task"]


def get_run_records(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "src.cli.cli_app"]


def assert_task_records(caplog, task_name: str, messages: list[str]) -> list[logging.LogRecord]:
    task_records = get_task_records(caplog)
    assert [r.message for r in task_records] == messages
    assert [r.__dict__["task_name"] for r in task_records] == [task_name] * len(messages)
    return task_records


def assert_run_error(caplog, message: str) -> None:
    """Check run logged a single error, and no command started"""
    run_records = get_run_records(caplog)
    assert [r.message for r in run_records] == [message]
    assert run_records[0].levelno == logging.ERROR
    assert run_records[0].__dict__["app.name"] == "cli"
    assert get_task_records(caplog) == []


@pytest.mark.usefixtures("run_setup")
def test_run_success(caplog):
    run(["succeed", "--count", "3"])

    assert_task_records(caplog, "succeed-task", ["Starting task", "Completed task"])
    assert get_run_records(caplog) == []

    command_record = next(r for r in caplog.records if r.message == "ran command")
    assert command_record.__dict__["count"] == 3
    assert command_record.__dict__["task_name"] == "succeed-task"


@pytest.mark.usefixtures("run_setup")
def test_run_command_failure(caplog):
    # The command's own task logs the error and exits, run doesn't log it again
    with pytest.raises(SystemExit) as exc_info:
        run(["fail"])

    assert exc_info.value.code == 1
    task_records = assert_task_records(
        caplog, "fail-task", ["Starting task", "Task failed", "Task exited with failure"]
    )
    assert isinstance(task_records[1].exc_info[1], ValueError)
    assert get_run_records(caplog) == []


@pytest.mark.usefixtures("run_setup")
@pytest.mark.parametrize(
    "args,error_message",
    [
        pytest.param(["--nope"], "No such option '--nope'.", id="invalid group option"),
        pytest.param(
            ["succeed", "--count", "abc"],
            "Invalid value for '--count': 'abc' is not a valid integer.",
            id="invalid command option",
        ),
        pytest.param(
            ["user", "create-csv", "--nope"],
            "No such option '--nope'.",
            id="invalid option in a sub group",
        ),
        pytest.param(["nope"], "No such command 'nope'.", id="unknown command"),
        pytest.param([], "no command given", id="no command"),
    ],
)
def test_run_invalid_arguments(caplog, capsys, args, error_message):
    with pytest.raises(SystemExit) as exc_info:
        run(args)

    assert exc_info.value.code == 2
    assert_run_error(caplog, f"Invalid CLI invocation: {error_message}")
    # click's usage message is still shown
    assert "Usage:" in capsys.readouterr().err


@pytest.mark.usefixtures("run_setup")
def test_run_interrupted_at_option_prompt(caplog, monkeypatch):
    # No input, so the prompt for --name gets EOF, which click treats the same as CTRL+C.
    # The prompt happens while parsing the arguments, before the command's task starts.
    monkeypatch.setattr("sys.stdin", io.StringIO())

    with pytest.raises(SystemExit) as exc_info:
        run(["prompt"])

    assert exc_info.value.code == 1
    assert_run_error(caplog, "CLI interrupted")


@pytest.mark.usefixtures("run_setup")
@pytest.mark.parametrize("args", [["--help"], ["succeed", "--help"]])
def test_run_help(caplog, capsys, args):
    run(args)

    assert "Usage:" in capsys.readouterr().out
    assert get_task_records(caplog) == []
    assert get_run_records(caplog) == []
