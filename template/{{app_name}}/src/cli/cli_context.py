"""
Shared state and helpers for CLI commands.

The root CLI group puts a CliContext on the click context, which with_db_session
uses to get a database session. See src/cli/commands/registry.py for how to add a command.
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
    as the first positional argument. Use `with db_session.begin():` for a
    transaction. Note the session also starts one automatically on its first
    query, after which calling db_session.begin() raises an error, so call it
    before running any queries.
    """

    def decorator(f: Callable[Concatenate[db.Session, P], T]) -> Callable[P, T]:
        @wraps(f)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            cli_context = click.get_current_context().find_object(CliContext)
            if cli_context is None:
                raise Exception(
                    "Command must be registered with cli.add_command, see src/cli/commands/registry.py"
                )

            with cli_context.db_client.get_session() as session:
                return f(session, *args, **kwargs)

        return wrapper

    return decorator
