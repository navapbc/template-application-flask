import os
import os.path as path
import re

import flask.testing
import pytest
from sqlalchemy import select
from sqlalchemy.orm import selectinload

import src.adapters.db as db
from src.db.models.user_models import User
from src.util import file_util
from tests.src.db.models.factories import UserFactory


@pytest.fixture
def prepopulate_user_table(enable_factory_create, db_session: db.Session) -> list[User]:
    # First make sure the table is empty, as other tests may have inserted data
    # and this test expects a clean slate (unlike most tests that are designed to
    # be isolated from other tests)
    records = db_session.scalars(select(User).options(selectinload("*")))

    for record in records:
        db_session.delete(record)

    from src.constants.lookup_constants import RoleType

    return [
        UserFactory.create(
            first_name="Jon", last_name="Doe", is_active=True, roles=[RoleType.ADMIN, RoleType.USER]
        ),
        UserFactory.create(
            first_name="Jane",
            last_name="Doe",
            is_active=False,
            roles=[RoleType.ADMIN, RoleType.USER],
        ),
        UserFactory.create(
            first_name="Alby",
            last_name="Testin",
            is_active=True,
            roles=[RoleType.ADMIN, RoleType.USER],
        ),
    ]


@pytest.fixture
def tmp_s3_folder(mock_s3_bucket):
    return f"s3://{mock_s3_bucket}/path/to/"


def test_create_user_csv_s3(
    prepopulate_user_table: list[User], cli_runner: flask.testing.FlaskCliRunner, tmp_s3_folder: str
):
    cli_runner.invoke(args=["user", "create-csv", "--dir", tmp_s3_folder, "--filename", "test.csv"])
    output = file_util.read_file(path.join(tmp_s3_folder, "test.csv"))
    expected_output = file_util.read_file(
        path.join(path.dirname(__file__), "test_create_user_csv_expected.csv")
    )
    assert output == expected_output


def test_create_user_csv_local(
    prepopulate_user_table: list[User],
    cli_runner: flask.testing.FlaskCliRunner,
    tmp_path: str,
):
    cli_runner.invoke(args=["user", "create-csv", "--dir", tmp_path, "--filename", "test.csv"])
    output = file_util.read_file(path.join(tmp_path, "test.csv"))
    expected_output = file_util.read_file(
        path.join(path.dirname(__file__), "test_create_user_csv_expected.csv")
    )
    assert output == expected_output


def test_default_filename(cli_runner: flask.testing.FlaskCliRunner, tmp_path: str):
    cli_runner.invoke(args=["user", "create-csv", "--dir", tmp_path])
    filenames = os.listdir(tmp_path)
    assert re.match(r"\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2}-user-roles.csv", filenames[0])
