"""
Shared state and helpers for CLI commands.

The root CLI group (see src/cli/cli_app.py) puts a CliContext on the click
context, which commands can use to get a database session:

    @my_group.command("do-thing")
    @with_db_session()
    def do_thing(db_session: db.Session) -> None:
        ...
"""

import dataclasses
from collections.abc import Callable
from functools import wraps
from typing import Concatenate

import click

import src.adapters.db as db


@dataclasses.dataclass
class CliContext:
    # Created lazily so commands that don't need the DB don't connect to it
    _db_client: db.DBClient | None = None

    @property
    def db_client(self) -> db.DBClient:
        if self._db_client is None:
            self._db_client = db.PostgresDBClient()
        return self._db_client


def with_db_session[**P, T]() -> Callable[
    [Callable[Concatenate[db.Session, P], T]], Callable[P, T]
]:
    """Decorator for CLI commands that need a database session.

    This decorator will create a new session object and pass it to the function
    as the first positional argument. A transaction is not started automatically.
    To start a transaction use db_session.begin()
    """

    def decorator(f: Callable[Concatenate[db.Session, P], T]) -> Callable[P, T]:
        @wraps(f)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            cli_context = click.get_current_context().find_object(CliContext)
            if cli_context is None:
                raise Exception("Command must be run via the root CLI group in src/cli/cli_app.py")

            with cli_context.db_client.get_session() as session:
                return f(session, *args, **kwargs)

        return wrapper

    return decorator
