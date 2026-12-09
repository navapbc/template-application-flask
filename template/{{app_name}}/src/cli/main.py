"""
Entrypoint for the application's CLI commands.

Run `python -m src.cli --help` (or `make cmd args="--help"`) to see the available commands.
"""

import logging
import pathlib

import click
import yaml

import src.logging
from src.api.users import user_cli
from src.cli.cli_context import CliContext
from src.logging.api_logger import init_general_logging


@click.group(help="Application commands")
@click.pass_context
def cli(ctx: click.Context) -> None:
    # Tests can pass in their own CliContext with the obj param
    ctx.ensure_object(CliContext)


cli.add_command(user_cli)


@cli.command("spec", help="Generate the OpenAPI spec")
@click.option("--output", default=None, help="File to write the spec to. Defaults to stdout.")
def spec(output: str | None) -> None:
    # Imported here so that other commands don't need to build the API app
    from src.app import create_app

    openapi_yaml = yaml.dump(create_app().openapi(), sort_keys=False)
    if output is None:
        click.echo(openapi_yaml)
    else:
        pathlib.Path(output).write_text(openapi_yaml)


def main() -> None:
    with src.logging.init("cli"):
        init_general_logging(logging.root, "cli")
        cli()
