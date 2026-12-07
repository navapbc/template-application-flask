"""Helper functions for testing database code."""

import contextlib
import logging
import uuid

from sqlalchemy import text

import src.adapters.db as db
from src.adapters.db.clients.postgres_config import get_db_config

logger = logging.getLogger(__name__)


@contextlib.contextmanager
def create_isolated_db(monkeypatch) -> db.DBClient:
    """
    Creates a temporary PostgreSQL schema and creates a database engine
    that connects to that schema. Drops the schema after the context manager
    exits.
    """
    schema_name = f"test_schema_{uuid.uuid4().int}"
    monkeypatch.setenv("DB_SCHEMA", schema_name)
    monkeypatch.setenv("DB_CHECK_CONNECTION_ON_INIT", "False")

    # To improve test performance, don't check the database connection
    # when initializing the DB client.
    db_client = db.PostgresDBClient()
    with db_client.get_connection() as conn:
        _create_schema(conn, schema_name)

        try:
            yield db_client

        finally:
            _drop_schema(conn, schema_name)


def _create_schema(conn: db.Connection, schema_name: str):
    """Create a database schema."""
    db_test_user = get_db_config().username

    with conn.begin():
        conn.execute(
            text(f"CREATE SCHEMA IF NOT EXISTS {schema_name} AUTHORIZATION {db_test_user};")
        )
    logger.info("create schema %s", schema_name)


def _drop_schema(conn: db.Connection, schema_name: str):
    """Drop a database schema."""
    with conn.begin():
        conn.execute(text(f"DROP SCHEMA {schema_name} CASCADE;"))
    logger.info("drop schema %s", schema_name)


def transactional_session(conn: db.Connection) -> db.Session:
    """
    Create a session that runs inside whatever transaction conn already has open.

    With join_transaction_mode="create_savepoint", the session's begin/commit/rollback
    only create, release, or roll back a SAVEPOINT, so code under test that commits
    never actually commits the outer transaction.
    """
    return db.Session(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")


def bind_sessions_to_connection(monkeypatch, db_client: db.DBClient, conn: db.Connection) -> None:
    """
    Make db_client.get_session() hand out sessions bound to conn instead of new
    connections from the pool, so the API (and anything else using the client)
    reads and writes inside the test's transaction.

    Note: db_client.get_connection() is left alone, raw connections from it are
    NOT part of the test transaction.
    """
    monkeypatch.setattr(db_client, "get_session", lambda: transactional_session(conn))
