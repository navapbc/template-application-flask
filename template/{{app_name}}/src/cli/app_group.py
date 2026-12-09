from collections.abc import Sequence
from typing import Any

import click

from src.task.background_task import background_task, get_background_task_name

# Task name used for errors that happen before a command is known, e.g. an unknown command
DEFAULT_TASK_NAME = "cli"


class AppGroup(click.Group):
    """Click group to use for the root group of the CLI.

    Each CLI command is decorated with background_task, which sets up logging and logs
    how the command ended. Click parses a command's arguments before calling it though,
    so errors while parsing them (invalid arguments, an unknown command, CTRL+C at an
    option prompt) happen before the command's background_task starts. This re-raises
    those inside a background_task, so they're logged the same way as everything else.
    """

    def main(
        self,
        args: Sequence[str] | None = None,
        prog_name: str | None = None,
        complete_var: str | None = None,
        standalone_mode: bool = True,
        **extra: Any,
    ) -> Any:
        if not standalone_mode:
            return super().main(args, prog_name, complete_var, standalone_mode=False, **extra)

        try:
            # Not standalone, so click raises these errors rather than handling them itself
            exit_code = super().main(args, prog_name, complete_var, standalone_mode=False, **extra)
        except (click.ClickException, click.Abort) as e:
            _raise_in_background_task(_get_task_name(e), e)
            # Unreachable, background_task exits the process on errors
            raise

        # Only set when ctx.exit(code) was called, eg. by --help, None otherwise
        raise SystemExit(exit_code if isinstance(exit_code, int) else 0)


def _get_task_name(error: click.ClickException | click.Abort) -> str:
    # Usage errors know which command's arguments were invalid
    command: click.Command | None = getattr(error, "cmd", None)
    task_name = get_background_task_name(command.callback) if command else None
    return task_name or DEFAULT_TASK_NAME


def _raise_in_background_task(task_name: str, error: Exception) -> None:
    @background_task(task_name)
    def raise_error() -> None:
        raise error

    raise_error()
