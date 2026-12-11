import os
import os.path as path
import re

import pytest

import src.adapters.db as db
from src.constants.lookup_constants import RoleType
from src.db.models.user_models import User
from src.util import file_util
from tests.conftest import AppCliRunner
from tests.src.db.models.factories import UserFactory


@pytest.fixture
def prepopulate_user_table(enable_factory_create, db_session: db.Session) -> list[User]:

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
    prepopulate_user_table: list[User],
    cli_runner: AppCliRunner,
    tmp_s3_folder: str,
    mock_s3_bucket_resource,
):
    result = cli_runner.invoke(
        args=["user", "create-csv", "--dir", tmp_s3_folder, "--filename", "test.csv"]
    )
    assert result.exit_code == 0, result.output
    output = file_util.read_file(path.join(tmp_s3_folder, "test.csv"))
    expected_output = file_util.read_file(
        path.join(path.dirname(__file__), "test_create_user_csv_expected.csv")
    )
    assert output == expected_output
    # Uploaded as a CSV, rather than S3's default of a generic binary file
    assert mock_s3_bucket_resource.Object("path/to/test.csv").content_type == "text/csv"


def test_create_user_csv_local(
    prepopulate_user_table: list[User],
    cli_runner: AppCliRunner,
    tmp_path: str,
):
    result = cli_runner.invoke(
        args=["user", "create-csv", "--dir", tmp_path, "--filename", "test.csv"]
    )
    assert result.exit_code == 0, result.output
    output = file_util.read_file(path.join(tmp_path, "test.csv"))
    expected_output = file_util.read_file(
        path.join(path.dirname(__file__), "test_create_user_csv_expected.csv")
    )
    assert output == expected_output


def test_default_filename(cli_runner: AppCliRunner, tmp_path: str):
    result = cli_runner.invoke(args=["user", "create-csv", "--dir", tmp_path])
    assert result.exit_code == 0, result.output
    filenames = os.listdir(tmp_path)
    assert re.match(r"\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2}-user-roles.csv", filenames[0])
