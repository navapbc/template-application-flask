import logging

import _pytest.monkeypatch
import boto3
import click.testing
import fastapi
import moto
import pytest
from fastapi.testclient import TestClient

import src.adapters.db as db
import src.app as app_entry
import src.logging.api_logger as api_logger
import src.logging.config as logging_config
import tests.src.db.models.factories as factories
from src.adapters.db import fastapi_db
from src.cli.cli_context import CliContext
from src.cli.commands.registry import cli
from src.db import models
from src.db.models.lookup.sync_lookup_values import sync_lookup_values
from tests.lib import db_testing

logger = logging.getLogger(__name__)

####################
# Monkeypatch setup
####################


# From https://github.com/pytest-dev/pytest/issues/363
@pytest.fixture(scope="session")
def monkeypatch_session():
    """
    Create a monkeypatch instance that can be used to
    monkeypatch global environment, objects, and attributes
    for the duration the test session.
    """
    mpatch = _pytest.monkeypatch.MonkeyPatch()
    yield mpatch
    mpatch.undo()


# From https://github.com/pytest-dev/pytest/issues/363
@pytest.fixture(scope="module")
def monkeypatch_module():
    mpatch = _pytest.monkeypatch.MonkeyPatch()
    yield mpatch
    mpatch.undo()


####################
# Logging
####################


@pytest.fixture(autouse=True)
def restore_global_log_context():
    """Undo changes a test makes to the process-wide log context, e.g. by running a
    background_task, which sets task_name and app.name, so they don't leak into other tests."""
    original = dict(api_logger._GLOBAL_LOG_CONTEXT)
    yield
    api_logger._GLOBAL_LOG_CONTEXT.clear()
    api_logger._GLOBAL_LOG_CONTEXT.update(original)


@pytest.fixture
def without_existing_console_handler():
    """Detach any console handler left on the root logger, e.g. by the session-scoped
    app fixture, so the test initializes logging from a clean state rather than
    reusing that handler."""
    existing = [h for h in logging.root.handlers if isinstance(h, logging_config._ConsoleHandler)]
    for handler in existing:
        logging.root.removeHandler(handler)
    yield
    for handler in existing:
        logging.root.addHandler(handler)


####################
# Test DB session
####################


@pytest.fixture(scope="session")
def db_client(monkeypatch_session) -> db.DBClient:
    """
    Creates an isolated database for the test session.

    Creates a new empty PostgreSQL schema, creates all tables in the new schema
    using SQLAlchemy, then returns a db.DBClient instance that can be used to
    get connections or sessions to this database schema. The schema is dropped
    after the test suite session completes.
    """

    with db_testing.create_isolated_db(monkeypatch_session) as db_client:
        with db_client.get_connection() as conn, conn.begin():
            models.metadata.create_all(bind=conn)

        sync_lookup_values(db_client)

        yield db_client


@pytest.fixture(scope="module")
def db_session(db_client: db.DBClient, db_connection) -> db.Session:
    """
    Returns a database session for the test module, bound to the module's transaction
    (see db_connection). Anything written with it during a test is rolled back after
    the test (see _db_test_savepoint), and anything written in module-scoped fixtures
    is rolled back once the module finishes.
    """
    with db_client.get_session() as session:
        yield session


@pytest.fixture(scope="module")
def enable_factory_create(monkeypatch_module, db_session) -> db.Session:
    """
    Allows the create method of factories to be called. By default, the create
    throws an exception to prevent accidental creation of database objects for tests
    that do not need persistence. Each test that needs to call Factory.create should pull in
    this fixture.

    Note this fixture is module-scoped, so once a test or fixture in a module uses it,
    the create method can be called for the rest of that module.
    """
    monkeypatch_module.setattr(factories, "_db_session", db_session)
    return db_session


@pytest.fixture(scope="module")
def db_connection(db_client, app, monkeypatch_module):
    """
    One connection + transaction per test module, rolled back when the module finishes.

    Both the test DB client and the API's DB client hand out sessions bound to this
    connection for the duration of the module.
    """
    with db_client.get_connection() as conn:
        outer_transaction = conn.begin()
        for client_to_patch in (db_client, fastapi_db.get_db(app)):
            db_testing.bind_sessions_to_connection(monkeypatch_module, client_to_patch, conn)

        yield conn

        outer_transaction.rollback()


@pytest.fixture(autouse=True)
def _db_test_savepoint(request):
    """
    Wrap every test that uses the DB in a SAVEPOINT, rolled back after the test.

    Module-scoped fixtures are always set up before this, so their data lands in
    the module transaction and survives; anything the test itself writes doesn't.
    """
    if "db_connection" not in request.fixturenames:
        yield
        return

    conn = request.getfixturevalue("db_connection")
    session = request.getfixturevalue("db_session")
    # Close out any savepoint the session still has open from module setup, so the
    # test savepoint sits below everything the test does (commit only releases it)
    session.commit()
    savepoint = conn.begin_nested()

    yield

    # End the session's own savepoint first so the test savepoint is innermost
    session.rollback()
    if savepoint.is_active:
        savepoint.rollback()
    # Drop cached state so the next test reloads objects from the DB, rather than
    # seeing attribute changes, or rows, from this test
    session.expire_all()


####################
# Test App & Client
####################


# Make app session scoped so the database connection pool is only created once
# for the test session. This speeds up the tests.
#
# It depends on db_client as that sets the DB_SCHEMA env var to the test schema
# (see db_testing.create_isolated_db), which has to happen before the app creates
# its DB client.
@pytest.fixture(scope="session")
def app(db_client) -> fastapi.FastAPI:
    return app_entry.create_app()


# Depending on db_connection makes the app's DB sessions run inside the module's
# transaction (and each test's savepoint), so anything written through the API is
# rolled back rather than committed to the shared schema.
@pytest.fixture
def client(app: fastapi.FastAPI, db_connection) -> TestClient:
    return TestClient(app)


class AppCliRunner(click.testing.CliRunner):
    """Runs commands from our root CLI group using the test DB client"""

    def __init__(self, cli_context: CliContext):
        super().__init__()
        self.cli_context = cli_context

    def invoke(self, args, **kwargs) -> click.testing.Result:  # type: ignore[override]
        return super().invoke(cli, args, obj=self.cli_context, **kwargs)


@pytest.fixture
def cli_runner(db_client: db.DBClient, db_connection) -> AppCliRunner:
    return AppCliRunner(CliContext(_db_client=db_client))


####################
# Auth
####################


@pytest.fixture
def api_auth_token(monkeypatch):
    auth_token = "abcd1234"
    monkeypatch.setenv("API_AUTH_TOKEN", auth_token)
    return auth_token


####################
# AWS Mock Fixtures
####################


@pytest.fixture
def reset_aws_env_vars(monkeypatch):
    # Reset the env vars so you can't accidentally connect
    # to a real AWS account if you were doing some local testing
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture
def mock_s3(reset_aws_env_vars):
    # https://docs.getmoto.org/en/stable/docs/configuration/index.html#whitelist-services
    with moto.mock_aws(config={"core": {"service_whitelist": ["s3"]}}):
        yield boto3.resource("s3")


@pytest.fixture
def mock_s3_bucket_resource(mock_s3):
    bucket = mock_s3.Bucket("test_bucket")
    bucket.create()
    yield bucket


@pytest.fixture
def mock_s3_bucket(mock_s3_bucket_resource):
    yield mock_s3_bucket_resource.name
