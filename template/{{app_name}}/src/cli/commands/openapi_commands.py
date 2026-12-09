import pathlib

import click
import yaml

from src.task.background_task import background_task


@click.command("spec", help="Generate the OpenAPI spec")
@click.option("--output", default=None, help="File to write the spec to. Defaults to stdout.")
@background_task("spec")
def spec(output: str | None) -> None:
    # Imported here so that other commands don't need to build the API app
    from src.app import create_app

    openapi_yaml = yaml.dump(create_app().openapi(), sort_keys=False)
    if output is None:
        click.echo(openapi_yaml)
    else:
        pathlib.Path(output).write_text(openapi_yaml)
