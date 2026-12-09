import logging

import click

import src.adapters.db as db
import src.services.users as user_service
from src.cli.cli_context import with_db_session
from src.task.background_task import background_task
from src.util import file_util
from src.util.datetime_util import utcnow

logger = logging.getLogger(__name__)


@click.group("user", help="User commands")
def user_cli() -> None:
    pass


@user_cli.command("create-csv", help="Create a CSV of all users and their roles")
@click.option(
    "--dir",
    default=".",
    help="Directory to save output file in. Can be an S3 path (e.g. 's3://bucketname/folder/') Defaults to current directory ('.').",
)
@click.option(
    "--filename",
    default=None,
    help="Filename to save output file as. Defaults to '[timestamp]-user-roles.csv.",
)
@background_task("user-create-csv")
@with_db_session()
def create_csv(db_session: db.Session, dir: str, filename: str | None) -> None:
    if filename is None:
        filename = utcnow().strftime("%Y-%m-%d-%H-%M-%S") + "-user-roles.csv"
    filepath = file_util.join(dir, filename)
    user_service.create_user_csv(db_session, filepath)
