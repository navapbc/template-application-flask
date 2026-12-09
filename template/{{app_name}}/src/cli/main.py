"""
Entrypoint for the application's CLI commands.

Run `python -m src.cli --help` (or `make cmd args="--help"`) to see the available commands.
"""

import pathlib

import click
import yaml

from src.api.users import user_cli
from src.cli.app_group import AppGroup
from src.cli.cli_context import CliContext
from src.task.background_task import background_task


# See AppGroup for how errors before a command starts (eg. invalid arguments) are logged.
# Every command must be decorated with background_task, which sets up logging for it.
@click.group(cls=AppGroup, help="Application commands")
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
