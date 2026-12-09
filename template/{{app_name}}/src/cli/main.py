"""
Entrypoint for the application's CLI commands.

Run `python -m src.cli --help` (or `make cmd args="--help"`) to see the available commands.
The CLI is run by calling run() below, see src/cli/__main__.py.
"""

import logging
import pathlib
import sys

import click
import yaml

import src.logging
from src.api.users import user_cli
from src.cli.cli_context import CliContext
from src.logging.api_logger import init_general_logging
from src.task.background_task import background_task

logger = logging.getLogger(__name__)


# Every command must be decorated with background_task, which sets up logging for it.
@click.group(help="Application commands")
@click.pass_context
def cli(ctx: click.Context) -> None:
    # Tests can pass in their own CliContext with the obj param
    ctx.ensure_object(CliContext)


cli.add_command(user_cli)


@cli.command("spec", help="Generate the OpenAPI spec")
@click.option("--output", default=None, help="File to write the spec to. Defaults to stdout.")
@background_task("spec")
def spec(output: str | None) -> None:
    # TODO - fix this
    # Imported here so that other commands don't need to build the API app
    from src.app import create_app

    openapi_yaml = yaml.dump(create_app().openapi(), sort_keys=False)
    if output is None:
        click.echo(openapi_yaml)
    else:
        pathlib.Path(output).write_text(openapi_yaml)


def run(args: list[str] | None = None) -> None:
    """Entrypoint for the CLI, see src/cli/__main__.py.

    Each command sets up logging and logs how it ended with its @background_task.
    Click parses a command's arguments before calling it though, so errors while
    parsing them (invalid arguments, an unknown command, CTRL+C at a prompt) are
    logged here instead.
    """
    try:
        # Not standalone, so click raises its errors rather than printing them and exiting
        cli.main(args, standalone_mode=False)
    except (click.ClickException, click.Abort) as e:
        with src.logging.init("cli"):
            init_general_logging(logging.root, "cli")

            if isinstance(e, click.Abort):
                logger.error("CLI interrupted")
                sys.exit(1)

            logger.error("Invalid CLI invocation: %s", _click_error_message(e))
            # Show click's usage message
            e.show()
            sys.exit(e.exit_code)


def _click_error_message(e: click.ClickException) -> str:
    # Running a group without a command "fails" with the group's help text as the message
    if isinstance(e, click.exceptions.NoArgsIsHelpError):
        return "no command given"
    return e.format_message()
