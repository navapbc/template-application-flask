# Convenience script for running alembic migration commands through a pyscript
# rather than the command line. This allows us to package and alias it for
# running on the production docker image from any directory.
import logging
import os

import alembic.command as command
from alembic.config import Config

from src.db.models.lookup.sync_lookup_values import sync_lookup_values
from src.task.background_task import background_task
from src.util import file_util

logger = logging.getLogger(__name__)
alembic_cfg = Config(file_util.join(os.path.dirname(__file__), "./alembic.ini"))

# Override the script_location to be absolute based on this file's directory.
alembic_cfg.set_main_option("script_location", os.path.dirname(__file__))


@background_task("db-migrate")
def up(revision: str = "head") -> None:
    command.upgrade(alembic_cfg, revision)
    # Lookup values are only synced here, so running alembic in any other way,
    # including migrating down, doesn't update them
    sync_lookup_values()


@background_task("db-migrate-down")
def down(revision: str = "-1") -> None:
    command.downgrade(alembic_cfg, revision)


@background_task("db-migrate-down-all")
def downall(revision: str = "base") -> None:
    command.downgrade(alembic_cfg, revision)
