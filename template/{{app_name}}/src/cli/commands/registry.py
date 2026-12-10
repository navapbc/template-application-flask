"""
The root CLI group, with every command registered on it.

Adding a command:

Put it in a file in src/cli/commands/ and register it (or its group) below with
cli.add_command. Every command must be decorated with background_task, which sets
up logging for it. Commands that need the database can use with_db_session, which
gets its DB client from the CliContext the root group sets up:

    @click.command("do-thing", help="Do a thing")
    @background_task("do-thing")
    @with_db_session()
    def do_thing(db_session: db.Session) -> None:
        ...

    cli.add_command(do_thing)

In tests, run commands with the cli_runner fixture, which runs them through the root
group using the test DB.
"""

import click

from src.cli.cli_context import CliContext
from src.cli.commands.openapi_commands import spec
from src.cli.commands.user_commands import user_cli


@click.group(help="Application commands")
@click.pass_context
def cli(ctx: click.Context) -> None:
    # Tests can pass in their own CliContext with the obj param
    ctx.ensure_object(CliContext)


#############################################
# CLI Commands
#
# Add any CLI commands created elsewhere below
#############################################
cli.add_command(user_cli)
cli.add_command(spec)
