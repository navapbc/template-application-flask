"""
This module has functionality to extend FastAPI with a database client.

To initialize, call register_db_client() with an instance
of a FastAPI app and an instance of a DBClient.

Example:
    import src.adapters.db as db
    import src.adapters.db.fastapi_db as fastapi_db

    db_client = db.PostgresDBClient()
    app = FastAPI()
    fastapi_db.register_db_client(db_client, app)

Then, in a request handler, use the DbSession dependency to get a
new database session that lasts for the duration of the request.

Example:
    from src.adapters.db.fastapi_db import DbSession

    @router.get("/health")
    def health(db_session: DbSession):
        with db_session.begin():
            ...

If you registered a client under a different name, build a dependency for it
with with_db_session():

    LegacyDbSession = Annotated[db.Session, Depends(fastapi_db.with_db_session("legacy_db"))]

Alternatively, if you want to get the database client directly, use the get_db
function.

Example:
    from fastapi import Request
    import src.adapters.db.fastapi_db as fastapi_db

    @router.get("/health")
    def health(request: Request):
        db_client = fastapi_db.get_db(request.app)
        # db_client.get_connection() or db_client.get_session()
"""

from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import Depends, FastAPI, Request

import src.adapters.db as db
from src.adapters.db.client import DBClient

_DEFAULT_CLIENT_NAME = "default"
_APP_STATE_KEY = "db_clients"


def register_db_client(
    db_client: DBClient, app: FastAPI, client_name: str = _DEFAULT_CLIENT_NAME
) -> None:
    """Add the database client to the app's state so that it can be
    accessed by request handlers.

    If you use multiple DB clients, you can differentiate them by
    specifying a client_name.

    see get_db
    """
    db_clients: dict[str, DBClient] = getattr(app.state, _APP_STATE_KEY, {})
    db_clients[client_name] = db_client
    setattr(app.state, _APP_STATE_KEY, db_clients)


def get_db(app: FastAPI, client_name: str = _DEFAULT_CLIENT_NAME) -> DBClient:
    """Get the database client for the given FastAPI app.

    Specify the same client_name as used in register_db_client to get the correct client
    """
    return getattr(app.state, _APP_STATE_KEY)[client_name]


def dispose_db_clients(app: FastAPI) -> None:
    """Close the connections of every DB client registered on the app, eg. on shutdown"""
    db_clients: dict[str, DBClient] = getattr(app.state, _APP_STATE_KEY, {})
    for db_client in db_clients.values():
        db_client.dispose()


def with_db_session(
    client_name: str = _DEFAULT_CLIENT_NAME,
) -> Callable[[Request], Iterator[db.Session]]:
    """Build a FastAPI dependency that provides a database session.

    A new session is created for each request and closed once the request
    finishes. Use `with db_session.begin():` for a transaction. Note the session
    also starts one automatically on its first query, after which calling
    db_session.begin() raises an error, so call it before running any queries.

    Usage:
        @router.get("/foo")
        def foo(db_session: Annotated[db.Session, Depends(with_db_session())]):
            ...

        @router.get("/bar")
        def bar(db_session: Annotated[db.Session, Depends(with_db_session("legacy_db"))]):
            ...

    For the default client, prefer the DbSession alias below.
    """

    def get_db_session(request: Request) -> Iterator[db.Session]:
        with get_db(request.app, client_name=client_name).get_session() as session:
            yield session

    return get_db_session


# Type alias for injecting a session from the default DB client into a route
DbSession = Annotated[db.Session, Depends(with_db_session())]
