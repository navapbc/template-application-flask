import os
import pathlib

import click
import yaml

from src.app import create_app
from src.task.background_task import background_task


@click.command("spec", help="Generate the OpenAPI spec")
@click.option("--output", default=None, help="File to write the spec to. Defaults to stdout.")
@background_task("spec")
def spec(output: str | None) -> None:
    # Disable the check to connect to the DB which removes
    # the dependency on the DB entirely from this command.
    os.environ["DB_CHECK_CONNECTION_ON_INIT"] = "False"
    # Create the OpenAPI spec
    openapi_yaml = yaml.dump(create_app().openapi(), sort_keys=False)
    if output is None:
        click.echo(openapi_yaml)
    else:
        pathlib.Path(output).write_text(openapi_yaml)
